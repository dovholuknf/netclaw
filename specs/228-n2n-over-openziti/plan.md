# Implementation Plan: spec 228 N2N over OpenZiti

**Branch**: `228-n2n-over-openziti` | **Spec**: [spec.md](spec.md) | **Research**: [research.md](research.md)

## Summary

Documentation plus a reproducible lab. No runtime code changes (Constitution: no new dependency, nothing in the
installer or HUD).

## Files

| File | Change |
|---|---|
| `docs/N2N-OVER-OPENZITI.md` | new guide |
| `labs/openziti/setup.sh`, `README.md`, `test_in2n_over_ziti.py`, `test_en2n_over_ziti.py` | new lab; tests skip unless `NETCLAW_ZITI_LAB=1` |
| `N2N-PEERING-NETCLAWS.md`, `docs/N2N-RISK.md`, `docs/IN2N-TRANSPORT-MIGRATION.md` | one link each |

The lab tests reuse the existing fixtures (`tests/n2n/test_internal_transport.py::_service`,
`test_exporter_tls_168.py::material`) and mirror the ngrok-forwarder assertions.

## Release

Docs-only: patch bump at merge time, coordinated with maintainers via `scripts/prepare-release.py`. Not bumped in
this PR.

## Tasks

- [x] T001 Prove iN2N strict enrollment/reconnect through `ziti tunnel proxy` / `ziti tunnel host` (live)
- [x] T002 Prove wrong TLS name refused over an open OpenZiti path (live)
- [x] T003 Prove eN2N pinned TLS 1.3 + consent through OpenZiti (live)
- [x] T004 Negative control: host tunneler stopped then restarted (live)
- [x] T005 `labs/openziti/setup.sh` and README; tests skip without the lab
- [x] T006 `docs/N2N-OVER-OPENZITI.md`, including hosted option
- [x] T007 Links from the three N2N docs
- [x] T008 Run `verify-spec-artifacts.py`, the N2N transport suites, and record results in verification.md
- [x] T009 zrok easiest path: guide section, lab README note; live tests over named zrok shares (live)
- [x] T010 `--access-grant` with three accounts: granted account reaches the share, ungranted refused (live)
- [x] T011 Review fixes: per-Border eN2N id/port with real bundle import in the lab, wrong-TLS test needs an open path, member status check, router policies, NetFoundry wording, no entities from the ziti-transport draft, deferred-draft status note
- [x] T012 Panel review fixes: per-Border bind and per-risk dial roles, `proxy.v1` loopback binding, zrok member
  accounts with `--access-grant`, both Border listen entries, `netclaw peering status` check, Mobile listener
  note, spec 108 comparison (live)
