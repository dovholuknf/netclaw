"""Lab: netclaw eN2N (Border to Border, public NCFED with pinned TLS 1.3) where Border A dials Border B
through an OpenZiti service instead of ngrok or a public port.

Mirrors tests/n2n/test_ngrok_transport_168.py::external_pair(direct=True) + test_public_ncfed_tls_pinned_identity_and_consent.
B listens on 127.0.0.1:42102 only. A's registry entry for B points at the ziti proxy (127.0.0.1:17181, identity border-a),
and the ziti host tunneler (identity border-host) delivers to 42102.

Each Border follows the guide: its own eN2N entry has a distinct id and a distinct local routing port (A 17182, B 17181),
and each imports the other's exported bundle with the real export_bundle/import_bundle.
"""
import os
import sys
from contextlib import asynccontextmanager
import asyncio

import pytest

NETCLAW = os.environ.get("NETCLAW_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
if not os.environ.get("NETCLAW_ZITI_LAB"):
    pytest.skip("live OpenZiti lab: see labs/openziti/README.md (set NETCLAW_ZITI_LAB=1)", allow_module_level=True)
sys.path.insert(0, os.path.join(NETCLAW, "tests", "n2n"))
sys.path.insert(0, os.path.join(NETCLAW, "mcp-servers", "protocol-mcp"))

from bgp.federation import certs  # noqa: E402
from bgp.federation.endpoint_registry import Registry, export_bundle, import_bundle  # noqa: E402
from test_internal_transport import _service  # noqa: E402

B_BIND = 42102
B_ZITI_PORT = int(os.environ.get("ZITI_EN2N_PORT", "17181"))
A_LOCAL_PORT = int(os.environ.get("ZITI_EN2N_PORT_A", "17182"))  # A's own number; only A dials here
NAMES = ("Border A", "Border B")


@asynccontextmanager
async def ziti_external_pair(tmp_path):
    services, entries, registries, servers, writers, peers = [], [], [], [], [], []
    for index in range(2):
        home = tmp_path / ('external-' + str(index))
        svc = _service(home, 65001 + index, '1.2.3.' + str(index + 1), NAMES[index])
        home.chmod(0o700)
        services.append(svc)
        svc.risk.set_role('border', risk_name='external' + str(index), enabled_stacks='in2n,en2n')
        ca, key = certs.create_risk_ca('external' + str(index))
        name = 'border' + str(index) + '.example.test'
        certificate, private = certs.issue_cert(ca, key, name, san=name)
        for label, value in [('ca', ca), ('cert', certificate), ('key', private)]:
            path = home / (label + '.pem'); path.write_text(value); path.chmod(0o600)
        entry = dict(id='en2n-' + 'ab'[index], direction='listen', service='en2n', profile='en2n-tls13-v1',
                     transport='direct_tcp', address_ref='ziti-ncfed-en2n-' + str(index),
                     routing_host='127.0.0.1', routing_port=0,
                     tls_server_name=name, ca_file=str(home / 'ca.pem'), application_identity=svc.local_identity,
                     application_trust=certs.key_fingerprint(certificate), bind_host='127.0.0.1', bind_port=0,
                     cert_file=str(home / 'cert.pem'), key_file=str(home / 'key.pem'))
        entries.append(entry)
        registry = Registry(home / 'transport/registry.json', str(index))
        registries.append(registry)
        svc.transport_registry = lambda registry=registry: registry

        async def accept(reader, writer, svc=svc, entry=entry):
            writers.append(writer)
            peers.append((svc.display_name, writer.get_extra_info('peername')))
            await svc.accept_public_ncfed(reader, writer, entry, 1)
        port = B_BIND if index == 1 else 0
        server = await asyncio.start_server(accept, '127.0.0.1', port)
        entry['bind_port'] = server.sockets[0].getsockname()[1]
        # Each Border's routing port is its own number on every host's tunneler/access (guide section 4).
        entry['routing_port'] = B_ZITI_PORT if index == 1 else A_LOCAL_PORT
        servers.append(server)
    for index in range(2):
        registries[index].replace({'schemaVersion': 2, 'installationId': str(index), 'revision': 1,
                                   'entries': [entries[index]]}, expected_revision=0)
        import_bundle(registries[index], export_bundle(entries[1 - index]), expected_revision=1)
        services[index].manager.local_consent(services[1 - index].local_as, services[1 - index].router_id)
    try:
        yield services, entries, peers
    finally:
        for svc in services:
            for ch in list(svc.channels.values()):
                await ch.close()
        for writer in writers:
            writer.close()
        for server in servers:
            server.close()
        for server in servers:
            await server.wait_closed()
        for svc in services:
            svc.manager.close()


@pytest.mark.asyncio
async def test_en2n_pinned_tls_and_consent_over_ziti(tmp_path):
    async with ziti_external_pair(tmp_path) as (services, entries, peers):
        a, b = services
        # A dials B. Caller-supplied stale address is ignored in favor of the approved registry (the ziti proxy).
        await a.open_channel(b.local_as, b.router_id, '192.0.2.1', 1)
        assert b.local_identity in a.channels
        assert a.local_identity in b.channels
        assert a.manager.is_federated(b.local_identity) and b.manager.is_federated(a.local_identity)
        assert a.channels[b.local_identity].authenticated
        assert b.channels[a.local_identity].attestation == 'possession'
        print('accepted connections:', peers)
        assert a.display_name != b.display_name
        assert peers and all(name == b.display_name and addr[0] == '127.0.0.1' for name, addr in peers)
