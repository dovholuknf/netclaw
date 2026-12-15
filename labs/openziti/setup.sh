#!/usr/bin/env bash
# Lab network for N2N over OpenZiti (spec 228). Creates identities, configs, services and
# policies on an OpenZiti network you are already logged in to (`ziti edge login ...`).
# A throwaway controller and router for this: `ziti edge quickstart` (one process, localhost:1280).
#
#   labs/openziti/setup.sh <output-dir>      # writes enrolled identity JSON files into <output-dir>
#
# Identities (role attribute):
#   border-host  #ncfed-hosts       tunneler on the Border host (spec 228, `ziti tunnel host`)
#   member-a     #ncfed-members     member side: tunneler proxy
#   border-a     #ncfed-peers       eN2N peer Border A's tunneler proxy
#
# Services:
#   ncfed-in2n       intercept border.ncfed.ziti:7180  -> host 127.0.0.1:42101
#   ncfed-en2n-b     intercept peerb.ncfed.ziti:7181   -> host 127.0.0.1:42102
set -euo pipefail
out=${1:?usage: setup.sh <output-dir>}
mkdir -p "$out"; chmod 700 "$out"

for pair in border-host:ncfed-hosts member-a:ncfed-members border-a:ncfed-peers; do
  name=${pair%%:*}; attr=${pair#*:}
  ziti edge create identity "$name" -a "$attr" -o "$out/$name.jwt"
  ziti edge enroll "$out/$name.jwt" -o "$out/$name.json"
  rm -f "$out/$name.jwt"; chmod 600 "$out/$name.json"
done

intercept() { # name address port
  ziti edge create config "$1" intercept.v1 \
    "{\"protocols\":[\"tcp\"],\"addresses\":[\"$2\"],\"portRanges\":[{\"low\":$3,\"high\":$3}]}"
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
host      ncfed-in2n-host 42101
service   ncfed-in2n ncfed-in2n-intercept,ncfed-in2n-host '#ncfed-hosts' '#ncfed-members'
intercept ncfed-en2n-intercept peerb.ncfed.ziti 7181
host      ncfed-en2n-host 42102
service   ncfed-en2n-b ncfed-en2n-intercept,ncfed-en2n-host '#ncfed-hosts' '#ncfed-peers'

# A quickstart network already has all-endpoints/all-routers policies; add them only if missing.
# Capture the listing first: `ziti ... | grep -q` under pipefail can fail on SIGPIPE and retry a duplicate create.
erp=$(ziti edge list edge-router-policies 'name="ncfed-all"')
grep -q ncfed-all <<<"$erp" ||
  ziti edge create edge-router-policy ncfed-all --edge-router-roles '#all' \
    --identity-roles '#ncfed-hosts,#ncfed-members,#ncfed-peers'
serp=$(ziti edge list service-edge-router-policies 'name="ncfed-all"')
grep -q ncfed-all <<<"$serp" ||
  ziti edge create service-edge-router-policy ncfed-all --edge-router-roles '#all' --service-roles '#all'
echo "identities in $out"
