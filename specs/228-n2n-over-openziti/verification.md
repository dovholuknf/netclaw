# Verification: spec 228 N2N over OpenZiti

Date: 2026-12-14. Host: Ubuntu 24.04 VM (Linux 6.8, x86_64), Python 3.12.3 venv with `protocol-mcp` requirements.
OpenZiti: `ziti edge quickstart` v2.0.9 in Docker (host network), tunnelers `ziti tunnel host|proxy` v2.0.9 in
separate containers, entities created as in `labs/openziti/setup.sh`.

## Honest status

| Area | Status |
|---|---|
| iN2N strict enrollment + reconnect through proxy/host tunnelers | **Live**, passes |
| Wrong TLS name refused with the OpenZiti path open | **Live**, passes |
| eN2N pinned TLS 1.3 + consent through tunnelers | **Live**, passes (host tunneler log: circuit with `sourceIdentity=border-a`) |
| Host tunneler stopped / restarted | **Live**: fails with `strict TLS connection lost`, then passes at the same address |
| Same 3 tests over named zrok private shares (zrok2 v2.0.12, zrok.io, one account) | **Live**, passes |
| zrok Border share stopped / restarted with the same token, member access untouched | **Live**: fails with `strict TLS connection lost`, then 2 passed |
| zrok `--access-grant <B email>` on A's share: B's access works, C (not granted) refused | **Live**, passes |
| Intercept-mode `ziti-edge-tunnel`, desktop tunnelers | **Not tested** |
| Hosted NetFoundry network | **Not tested** (same tunnelers and services; only the controller differs) |
| Full daemon (`bgp-daemon-v2.py`) with systemd tunnelers | **Not tested**; the tests drive `FederationService` and exporter TLS directly, as the existing ngrok/direct tests do |

## Commands

| Command | Result |
|---|---|
| `python3 scripts/verify-spec-artifacts.py` | exit 0 |
| `NETCLAW_ZITI_LAB=1 python -m pytest -q -o asyncio_mode=auto labs/openziti` | 3 passed |
| `docker stop <host tunneler>`; same in2n test | 1 failed: `ConnectionError: strict TLS connection lost` (expected) |
| `docker start <host tunneler>`; `labs/openziti/test_in2n_over_ziti.py` | 2 passed |
| `python -m pytest labs/openziti` without `NETCLAW_ZITI_LAB` | 2 skipped (module level) |
| `python -m pytest -q -o asyncio_mode=auto tests/n2n/test_endpoint_registry_168.py tests/n2n/test_exporter_tls_168.py tests/n2n/test_ngrok_transport_168.py tests/n2n/test_direct_transport_168.py tests/n2n/test_internal_transport.py` | 107 passed (no code changed; regression check) |

zrok (2026-12-14): `zrok2 create share -b tcpTunnel -s <name>` for in2n and en2n; `zrok2 share private --headless
--share-token <name> 127.0.0.1:42101|42102`; `zrok2 access private --headless <name> --bind 127.0.0.1:17180|17181`.

| Command | Result |
|---|---|
| `NETCLAW_ZITI_LAB=1 python -m pytest -q -o asyncio_mode=auto labs/openziti` | 3 passed |
| kill in2n `share private`; `labs/openziti/test_in2n_over_ziti.py` | 1 failed (`strict TLS connection lost`), 1 passed (wrong TLS name, by design) |
| restart `share private --share-token <same>`; same test | 2 passed |
| `zrok2 delete share <name>` x2 | shares removed |

Three accounts (2026-12-14), one throwaway zrok environment each: A ran `zrok2 create share -b tcpTunnel -s <name>
--access-grant <B's email>` and `share private` on `127.0.0.1:42101`.

| Command | Result |
|---|---|
| B: `zrok2 access private <name> --bind 127.0.0.1:17180`; `labs/openziti/test_in2n_over_ziti.py` | 2 passed |
| C: `zrok2 access private <name> --bind 127.0.0.1:17190` | refused: `401 unauthorized`, no listener |
| delete share, `zrok2 disable` x3 | cleaned up |

Review fixes (2026-12-14, zrok named shares, one account): the eN2N lab now gives each Border its own entry id
and port and imports the other's real `export_bundle` output (the old fixed `17181` on every Border made
`import_bundle` refuse with `duplicate registry ID or public address`). The wrong-TLS-name test first makes an
admitted dial over the path, then expects netclaw's TLS failure.

| Command | Result |
|---|---|
| `NETCLAW_ZITI_LAB=1 python -m pytest -q -o asyncio_mode=auto labs/openziti` | 3 passed |
| in2n share stopped; `labs/openziti/test_in2n_over_ziti.py` | 2 failed (both now need the path) |
| share restarted with the same token; `labs/openziti` | 3 passed |

Panel review fixes (2026-12-15, `ziti edge quickstart`, ziti v2.0.9): `setup.sh` now gives Border B's host,
members and peers their own roles (`#ncfed-host-b`, `#ncfed-members-b`, `#ncfed-peers-b`), adds a `proxy.v1`
config with `"binding":"127.0.0.1"` to each service, and scopes the service router policy to the two services.

| Command | Result |
|---|---|
| `ss -ltn` with both `ziti tunnel proxy` running | `127.0.0.1:17180` and `127.0.0.1:17181` only (was `0.0.0.0` without `proxy.v1`) |
| `NETCLAW_ZITI_LAB=1 python -m pytest -q -o asyncio_mode=auto --timeout 120 labs/openziti` | 3 passed |
| host tunneler log | circuits with `sourceIdentity=member-a` and `sourceIdentity=border-a` |
| second `ziti tunnel host` with the same `#ncfed-host-b` role; `ziti edge list terminators` | 2 equal terminators for `ncfed-in2n` |

`TMPDIR` and `--basetemp` were on `/dev/shm` because SQLite fsync on this VM makes each `FederationService` take
~14 s on disk.

No runtime code, MCP, installer, HUD or catalog surface changed, so `reconcile-mcp.py`, `verify-catalog-coverage.py`
and the contract suites are unaffected.
