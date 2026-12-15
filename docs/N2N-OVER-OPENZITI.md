# N2N over OpenZiti: no inbound ports on the Border

Distributed iN2N members and eN2N peers have to reach the Border's listeners. The existing choices are a
reachable cloud address ([direct](../specs/168-ngrok-transport-contract/deferred-docs/REMOTE-TRANSPORT.md)) or an
[ngrok](../specs/168-ngrok-transport-contract/deferred-docs/NGROK-TRANSPORT.md) reserved TCP address. OpenZiti
is a third choice: the Border keeps its listeners on `127.0.0.1`, and an OpenZiti tunneler on the Border host
makes **outbound** connections to the OpenZiti network. Only identities you authorize can dial the service.
Nothing listens on a public address, so there is nothing to scan, no firewall hole and no address that changes
on restart.

This needs **no NetClaw code change**. The registry entry is an ordinary schema-2 `direct_tcp` entry whose
routing address is the member's local tunneler. NetClaw's own TLS, pinned application trust, exporter binding and
consent still decide who is admitted. OpenZiti only decides who can reach the port. Spec: `specs/221-n2n-over-openziti/`.

> **Status:** lab-proven guidance. It builds on the schema-2 endpoint registry from spec 168, whose deployment
> guides are still deferred drafts. Treat this the same way: review each step; it is not a supported rollout path.

```
member --tcp--> ziti tunneler (member host) ==OpenZiti==> ziti tunneler (Border host) --tcp--> 127.0.0.1:42101
                 dial: identity #ncfed-members              bind: identity #ncfed-hosts       Border exporter-TLS
```

Two ways to get there:

| | Easiest: [zrok](https://zrok.io) | Teams: OpenZiti tunnelers (sections 1-5) |
|---|---|---|
| For | one person, or a few friends | an organization |
| You run | nothing but the `zrok2` CLI (zrok.io is built on OpenZiti) | a controller and routers, or [NetFoundry](#hosted-option) |
| Who can reach the port | your account, plus accounts you `--access-grant` | identities and roles, by policy, with posture checks |

## Easiest path: zrok

Each host runs `zrok2 enable <account token>` once. On the Border host, reserve a **named** share once and run it:

```sh
zrok2 create share -b tcpTunnel -s ncfed-in2n-myname                 # once; the name is the stable address
zrok2 share private --headless --share-token ncfed-in2n-myname 127.0.0.1:42101
```

On each member host:

```sh
zrok2 access private --headless ncfed-in2n-myname --bind 127.0.0.1:17180
```

The registry entries are the ones in section 4 (`routing_host:routing_port` = `127.0.0.1:17180`). eN2N is the
same with one share per Border (`127.0.0.1:42102`); each peer binds that Border's own port number (section 4).

- **Use a named share.** `zrok2 share private` without `--share-token` gets a new token every run, which is the
  ngrok problem again. With the name, the Border can restart its share and members reconnect without any change.
- **Private shares are closed.** Only your own account can access them. To let a friend's members in, add
  `--access-grant <their account email>` to `create share` (repeat it per account). Any account not granted is
  refused by zrok before it reaches the Border. Never use `--open`: it lets any zrok account reach the port.
- zrok decides only who reaches the port. NetClaw's TLS name, pinned anchor, enrollment token and consent still
  decide who is admitted, as with OpenZiti tunnelers.
- Run both commands under systemd so they restart with the host. Remove the share with `zrok2 delete share <name>`.

## 1. An OpenZiti network

You need a controller and at least one edge router. To try it out, `ziti edge quickstart` runs both in one
process. For production, see *Hosted option* below, or run your own following the
[OpenZiti docs](https://openziti.io/docs/).

## 2. Identities, services and policies

`labs/openziti/setup.sh <dir>` creates everything below on the network you are logged in to and writes enrolled
identity files. By hand, for iN2N:

```sh
ziti edge create identity border-host -a ncfed-hosts   -o border-host.jwt
ziti edge create identity member-a    -a ncfed-members -o member-a.jwt
ziti edge create config ncfed-in2n-intercept intercept.v1 \
  '{"protocols":["tcp"],"addresses":["border.ncfed.ziti"],"portRanges":[{"low":7180,"high":7180}]}'
ziti edge create config ncfed-in2n-host host.v1 '{"protocol":"tcp","address":"127.0.0.1","port":42101}'
ziti edge create service ncfed-in2n --configs ncfed-in2n-intercept,ncfed-in2n-host
ziti edge create service-policy ncfed-in2n-bind Bind --service-roles @ncfed-in2n --identity-roles '#ncfed-hosts'
ziti edge create service-policy ncfed-in2n-dial Dial --service-roles @ncfed-in2n --identity-roles '#ncfed-members'
```

For eN2N, create one service per Border that accepts peers (`ncfed-en2n-b`, host `127.0.0.1:42102`) and give
the Dial policy to the peer Borders' identities (`#ncfed-peers`). Identities and services also need router
policies. A quickstart network has them; otherwise:

```sh
ziti edge create edge-router-policy ncfed-all --edge-router-roles '#all' --identity-roles '#ncfed-hosts,#ncfed-members,#ncfed-peers'
ziti edge create service-edge-router-policy ncfed-all --edge-router-roles '#all' --service-roles '@ncfed-in2n,@ncfed-en2n-b'
```

Enroll each identity on its own host
(`ziti edge enroll <name>.jwt`) and keep the resulting JSON private (0600).

## 3. Tunnelers

On the Border host, host the service. This makes an outbound connection only:

```sh
ziti tunnel host --identity border-host.json
```

On each member host (and on each eN2N peer Border that dials), run a tunneler that dials. Two modes:

| Mode | Command | Member's `routing_host:routing_port` |
|---|---|---|
| proxy (tested) | `ziti tunnel proxy ncfed-in2n:17180 --identity member-a.json` | `127.0.0.1:17180` |
| intercept (not tested here) | `ziti-edge-tunnel run -i member-a.json` (DNS + tproxy) | `border.ncfed.ziti:7180` |

Use systemd (or the OpenZiti packages' units) for both, so they restart with the host.

## 4. Registry entries

Use the normal schema-2 registry ([field reference](../specs/168-ngrok-transport-contract/deferred-docs/REMOTE-TRANSPORT.md)):

| Field | Border listen entry | Member dial entry |
|---|---|---|
| `transport` | `direct_tcp` | `direct_tcp` |
| `address_ref` | an operator reference, e.g. `ziti-ncfed-in2n` | same |
| `routing_host`, `routing_port` | what members dial: `127.0.0.1` / `17180` (proxy mode) | same |
| `bind_host`, `bind_port` | `127.0.0.1` / `42101` (the service's `host.v1` target) | (none) |
| `tls_server_name`, `ca_file` | **the Border certificate's name**, not the ziti address | same |

The TLS name stays independent of the routing address, exactly as for ngrok. A member that dials the wrong
service, or reaches something else on that port, is refused on the TLS name and pinned anchor. Lab result: a
member admitted over the path is refused when only its `tls_server_name` is wrong.

Export, review and import the Border bundle as usual
(`netclaw peering transport export|import`). The member's routing address is its own local tunneler, so one
Border bundle works for every member that runs the same proxy port.

**eN2N between Borders: give every Border its own entry id and port number.** A Border's exported eN2N bundle
carries its `id` and `routing_port`, and a registry refuses two entries with the same id or the same
`routing_host:routing_port`. So agree one number per Border across the federation (for example Border A
`en2n-a` / `17182`, Border B `en2n-b` / `17181`). Each Border's own eN2N listen entry uses its number, and every
other Border runs its proxy or `zrok2 access` for that Border on the same number. Keep `17180` (iN2N) out of the
list. Lab: two Borders set up this way import each other's real exported bundles and peer.

## 5. Check it

- `ss -ltn` on the Border shows the iN2N/eN2N listeners only on `127.0.0.1`.
- On the Border, `netclaw peering transport status` reports the member connected. On a member, check the member
  daemon with `scripts/federation-control.py status` (the ngrok status command does not cover members).
- The Border host tunneler's log shows a circuit with the member's identity as `sourceIdentity`.
- Stop the Border's host tunneler: members report the connection lost. Start it: they reconnect at the same
  address, with no registry change.

## Hosted option

Running your own OpenZiti network means running and upgrading a controller and edge routers, their PKI and their
availability. If you prefer not to run these, [NetFoundry](https://netfoundry.io/), which created and maintains
OpenZiti, offers hosted OpenZiti networks (controller and routers); the steps above then start at step 2. Nothing in NetClaw changes: the
tunnelers, services and registry entries are the same.

## Limits

- OpenZiti decides reachability; it does not replace NetClaw's TLS, pinning, enrollment tokens or consent. Keep
  all of them.
- Tested with `ziti tunnel proxy` / `ziti tunnel host` (ziti v2.0.9). Intercept-mode tunnelers and Windows/macOS
  desktop tunnelers should work the same way but were not tested.
- zrok tested with `zrok2` v2.0.12 on zrok.io, including `--access-grant` across three accounts.
- The Border still runs TCP listeners on loopback. Removing them entirely would need an in-process transport,
  which is a code change and not part of this guide.
- With a registry, `netclaw peering announce` advertises the loopback routing address. Peers that use a registry
  ignore it (they dial their approved entry), so it is harmless, but do not hand it to peers without one.
