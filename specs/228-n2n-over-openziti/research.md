# Research: spec 228

## R1. Does N2N need code changes to run over OpenZiti?

No. The schema-2 `direct_tcp` entry already separates the routing address from the TLS name (spec 168). A member's
`routing_host:routing_port` can be its local proxy tunneler (`127.0.0.1:17180`); the Border's `bind_host` can be
`127.0.0.1`. Proven with the strict iN2N and eN2N tests (verification.md).

## R2. Proxy vs intercept tunnelers

`ziti tunnel proxy <service>:<port>` listens on a local port for one service: no DNS or root needed, easy to run
under systemd. `ziti-edge-tunnel` intercepts DNS names (`border.ncfed.ziti`) with tproxy and needs privileges. Proxy
mode is tested and recommended for members; intercept mode is documented as untested.

## R3. Trust boundaries

OpenZiti authenticates identities (x509, enrolled) and authorizes Dial/Bind by policy, so only enrolled members can
reach the port. NetClaw still authenticates the Border (TLS name + pinned anchor) and the member (enrollment token,
possession). Lab check: a wrong TLS name is refused even though the overlay path is open, so OpenZiti can never
weaken NetClaw's admission.

## R4. Alternatives considered

- ngrok reserved TCP: needs a paid plan; endpoint changes on the free plan (README, spec 053).
- Public cloud address: needs a firewall hole and a reachable address (spec 168 direct mode).
- WireGuard/Tailscale: also fine; OpenZiti adds per-service policy and needs no inbound port on either side.

## R5. Hosted option and NetFoundry

Self-hosting OpenZiti means operating a controller, edge routers and their PKI. NetFoundry created and maintains
OpenZiti and runs hosted networks. The repo already names commercial options where they help (ngrok paid plan,
vendor MCPs such as Qualys, NetScaler, Auvik), so one factual paragraph fits. No price or limit claims (they change).

## R6. zrok as the easiest path

zrok (zrok.io, built on OpenZiti) gives private `tcpTunnel` shares: the Border runs `zrok2 share private`
(outbound only), members run `zrok2 access private --bind`. No controller, router or policy to run. Private shares
are closed to the owner's account; `--access-grant <account email>` on `zrok2 create share` adds others (verified: granted account works, ungranted gets 401), `--open` lets
any zrok account dial and is not recommended. An unnamed share gets a new token each run, so the guide requires a
named share (`zrok2 create share -s <name>`, then `--share-token <name>`); verification shows the address survives a
share restart. Teams still want OpenZiti tunnelers (identities, roles, posture, self-hosted or NetFoundry).
