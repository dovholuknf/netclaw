# Feature Specification: N2N over OpenZiti tunnelers (no inbound Border port)

**Feature Branch**: `221-n2n-over-openziti`
**Created**: 2026-12-14
**Status**: Draft for maintainer review (documentation and lab only; no runtime code)
**Input**: Distributed iN2N members and eN2N peers must reach the Border. Today that means a reachable cloud
address (`direct_tcp`, spec 168) or an ngrok reserved TCP address (needs a paid plan; an ephemeral address changes
on restart, which spec 053 works around with re-announce). OpenZiti is an open-source (Apache-2.0) zero-trust
overlay: tunnelers make outbound connections only, and only authorized identities can dial a service. Document
and prove how to carry N2N over it with the existing `direct_tcp` contract.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Distributed member, Border with no inbound port (Priority: P1)

An operator runs the Border on a host with no public address (home lab, private DC, NAT). Members on other hosts
enroll and reconnect through OpenZiti tunnelers. The Border's iN2N listener stays on `127.0.0.1`.

**Independent Test**: `labs/openziti/test_in2n_over_ziti.py::test_strict_enrollment_and_reconnect_over_ziti` with
a live OpenZiti network: strict enrollment (pinned anchor, possession attestation), reconnect with a fresh exporter
binding, Border listener on loopback only.

**Acceptance Scenarios**:

1. **Given** the Border listens on `127.0.0.1:42101` and a host tunneler binds `ncfed-in2n`, **When** a member dials
   its local proxy tunneler, **Then** enrollment and reconnect succeed with the same assertions as the ngrok test.
2. **Given** the OpenZiti path is open, **When** the member uses a wrong `tls_server_name`, **Then** it is refused.
3. **Given** the host tunneler is stopped, **Then** the member reports the connection lost; **When** it restarts,
   **Then** the member reconnects at the same address with no registry change.

### User Story 2 - eN2N peering without a public port (Priority: P2)

Border A peers with Border B (pinned TLS 1.3, mutual consent) through OpenZiti; B listens on loopback only.

**Independent Test**: `labs/openziti/test_en2n_over_ziti.py` with a live OpenZiti network.

### User Story 3 - Find it (Priority: P2)

An operator reading the N2N docs about reachability finds the OpenZiti option, and the hosted option for production.

### User Story 4 - Easiest path with zrok, no controller (Priority: P2)

A single operator (or a few friends) runs no controller: the Border runs a named zrok private share, members run
`zrok2 access private`. Same tests, same registry entries.

**Independent Test**: `labs/openziti` tests with zrok shares instead of tunnelers; stop and restart the Border's
share with the same token, members reconnect with no change.

## Requirements *(mandatory)*

- **FR-001**: `docs/N2N-OVER-OPENZITI.md` explains the topology, the OpenZiti entities (identities, intercept/host
  configs, service, Bind/Dial policies), the tunneler commands, and the registry entries.
- **FR-002**: The registry entries are ordinary schema-2 `direct_tcp` entries. `tls_server_name` stays the Border
  certificate's name, independent of the OpenZiti address.
- **FR-003**: The guide states plainly that OpenZiti decides reachability only; NetClaw TLS, pinning, enrollment
  tokens and consent are unchanged and required.
- **FR-004**: `labs/openziti/setup.sh` creates the lab entities; live tests skip unless `NETCLAW_ZITI_LAB=1`.
- **FR-005**: The guide links from `N2N-PEERING-NETCLAWS.md` (re-announce), `docs/N2N-RISK.md` (key properties) and
  `docs/IN2N-TRANSPORT-MIGRATION.md` (distributed Border).
- **FR-006**: A short, factual hosted-option paragraph names NetFoundry (creator and maintainer of OpenZiti) for
  operators who do not want to run a controller and routers. No pricing or marketing claims.
- **FR-007**: No runtime code, dependency, installer, HUD or MCP surface changes.
- **FR-008**: The guide offers zrok (`zrok2` private `tcpTunnel` shares) as the easiest path for one person or a
  few friends, with OpenZiti tunnelers for teams. It requires a named share (stable address), keeps shares closed
  (`--access-grant`, never `--open`), and repeats that NetClaw admission is unchanged.

## Success Criteria

- **SC-001**: The three live lab tests pass against a real OpenZiti network; `ss -ltn` shows the Border listeners on
  loopback only.
- **SC-002**: `scripts/verify-spec-artifacts.py` passes; the existing N2N transport suites are unchanged.
- **SC-003**: The three lab tests pass over named zrok private shares; the share stop/restart control holds.

## Out of scope

- An in-process transport where the Border opens no TCP listener at all (a code change; possible follow-up).
- Intercept-mode (`ziti-edge-tunnel`) and desktop tunnelers: expected to work, not tested here.
