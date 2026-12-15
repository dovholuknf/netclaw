#!/usr/bin/env bash
# Lab network for N2N over OpenZiti (spec 228). Creates identities, configs, services and
# policies on an OpenZiti network you are already logged in to (`ziti edge login ...`).
# A throwaway controller and router for this: `ziti edge quickstart` (one process, localhost:1280).
#
#   labs/openziti/setup.sh <output-dir>      # writes enrolled identity JSON files into <output-dir>
#
# Identities (role attribute). Roles are per Border: every identity that binds a service hosts it, so two
# Border hosts that shared one bind role would each receive the other's dials.
#   border-host  #ncfed-host-b      tunneler on Border B's host (spec 228, `ziti tunnel host`)
#   member-a     #ncfed-members-b   member of Border B's risk: tunneler proxy
#   border-a     #ncfed-peers-b     eN2N peer Border A's tunneler proxy, dialing Border B
#
# Services (the proxy.v1 config keeps `ziti tunnel proxy` on loopback; without it the proxy listens on 0.0.0.0):
#   ncfed-in2n       intercept border.ncfed.ziti:7180, proxy 127.0.0.1:17180 -> host 127.0.0.1:42101
#   ncfed-en2n-b     intercept peerb.ncfed.ziti:7181,  proxy 127.0.0.1:17181 -> host 127.0.0.1:42102
set -euo pipefail
out=${1:?usage: setup.sh <output-dir>}
mkdir -p "$out"; chmod 700 "$out"

for pair in border-host:ncfed-host-b member-a:ncfed-members-b border-a:ncfed-peers-b; do
  name=${pair%%:*}; attr=${pair#*:}
  ziti edge create identity "$name" -a "$attr" -o "$out/$name.jwt"
  ziti edge enroll "$out/$name.jwt" -o "$out/$name.json"
  rm -f "$out/$name.jwt"; chmod 600 "$out/$name.json"
done

intercept() { # name address port
  ziti edge create config "$1" intercept.v1 \
    "{\"protocols\":[\"tcp\"],\"addresses\":[\"$2\"],\"portRanges\":[{\"low\":$3,\"high\":$3}]}"
}
proxy() { # name port
  ziti edge create config "$1" proxy.v1 "{\"protocols\":[\"tcp\"],\"port\":$2,\"binding\":\"127.0.0.1\"}"
}
host() { # name port
  ziti edge create config "$1" host.v1 "{\"protocol\":\"tcp\",\"address\":\"127.0.0.1\",\"port\":$2}"
}
service() { # name configs bind-role dial-role
  ziti edge create service "$1" --configs "$2"
  ziti edge create service-policy "$1-bind" Bind --service-roles "@$1" --identity-roles "$3"
  ziti edge create service-policy "$1-dial" Dial --service-roles "@$1" --identity-roles "$4"
}

# Border and peers keep their TCP listeners on loopback; tunnelers carry the bytes.
intercept ncfed-in2n-intercept border.ncfed.ziti 7180
proxy     ncfed-in2n-proxy 17180
host      ncfed-in2n-host 42101
service   ncfed-in2n ncfed-in2n-intercept,ncfed-in2n-proxy,ncfed-in2n-host '#ncfed-host-b' '#ncfed-members-b'
intercept ncfed-en2n-intercept peerb.ncfed.ziti 7181
proxy     ncfed-en2n-proxy 17181
host      ncfed-en2n-host 42102
service   ncfed-en2n-b ncfed-en2n-intercept,ncfed-en2n-proxy,ncfed-en2n-host '#ncfed-host-b' '#ncfed-peers-b'

# A quickstart network already has all-endpoints/all-routers policies; add them only if missing.
# Capture the listing first: `ziti ... | grep -q` under pipefail can fail on SIGPIPE and retry a duplicate create.
erp=$(ziti edge list edge-router-policies 'name="ncfed-b"')
grep -q ncfed-b <<<"$erp" ||
  ziti edge create edge-router-policy ncfed-b --edge-router-roles '#all' \
    --identity-roles '#ncfed-host-b,#ncfed-members-b,#ncfed-peers-b'
serp=$(ziti edge list service-edge-router-policies 'name="ncfed-b"')
grep -q ncfed-b <<<"$serp" ||
  ziti edge create service-edge-router-policy ncfed-b --edge-router-roles '#all' \
    --service-roles '@ncfed-in2n,@ncfed-en2n-b'
echo "identities in $out"
