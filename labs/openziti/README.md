# OpenZiti lab (spec 221)

Live evidence that N2N runs through OpenZiti tunnelers with no NetClaw change
([docs/N2N-OVER-OPENZITI.md](../../docs/N2N-OVER-OPENZITI.md)). The tests skip unless `NETCLAW_ZITI_LAB=1`.

## Bring up

```sh
ziti edge quickstart --home /tmp/zq &          # controller localhost:1280 + router :3022, admin/admin
ziti edge login localhost:1280 -u admin -p admin -y
labs/openziti/setup.sh /tmp/zids               # identities, configs, services, policies
ziti tunnel host  -i /tmp/zids/border-host.json &                    # Border side (outbound only)
ziti tunnel proxy ncfed-in2n:17180   -i /tmp/zids/member-a.json &    # member dials 127.0.0.1:17180
ziti tunnel proxy ncfed-en2n-b:17181 -i /tmp/zids/border-a.json &    # peer Border A dials 127.0.0.1:17181
```

## Run

```sh
NETCLAW_ZITI_LAB=1 python -m pytest -q -o asyncio_mode=auto labs/openziti
```

| Test | Shows |
|---|---|
| `test_in2n_over_ziti.py::test_strict_enrollment_and_reconnect_over_ziti` | strict iN2N enrollment and reconnect (pinned anchor, possession attestation, fresh exporter binding) with the Border listening on `127.0.0.1:42101` only |
| `test_in2n_over_ziti.py::test_wrong_tls_name_still_refused_over_ziti` | a dial admitted over the path is refused when only its TLS name is wrong (fails if the path is down) |
| `test_en2n_over_ziti.py` | eN2N Border A dials Border B (pinned TLS 1.3, mutual consent) after each imports the other's real exported bundle with its own id and port (A 17182, B 17181); B listens on `127.0.0.1:42102` only |

Negative control: stop `ziti tunnel host` and the iN2N test fails with `strict TLS connection lost`; start it
again and the test passes at the same address.

## zrok instead of a controller

The same tests run over zrok private shares (`zrok2 enable` done once; names are examples):

```sh
zrok2 create share -b tcpTunnel -s ncz-in2n && zrok2 create share -b tcpTunnel -s ncz-en2n
zrok2 share private  --headless --share-token ncz-in2n 127.0.0.1:42101 &
zrok2 share private  --headless --share-token ncz-en2n 127.0.0.1:42102 &
zrok2 access private --headless ncz-in2n --bind 127.0.0.1:17180 &
zrok2 access private --headless ncz-en2n --bind 127.0.0.1:17181 &
# afterwards: stop them, then zrok2 delete share ncz-in2n; zrok2 delete share ncz-en2n
```

The negative control is the same: stop the `share private` for `ncz-in2n`, then restart it with the same token.

Ports `42101`/`42102` are fixed by the `host.v1` configs in `setup.sh`.
