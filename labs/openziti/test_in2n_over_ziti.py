"""Lab: netclaw iN2N strict enrollment with the member dialing through an OpenZiti service.

Same assertions as tests/n2n/test_ngrok_transport_168.py::test_strict_enrollment_reconnect_behind_loopback_forwarding,
but the byte forwarder is replaced by a real ziti path:

  member --tcp--> ziti tunnel proxy (127.0.0.1:ZITI_DIAL_PORT, identity member-a)
         --ziti fabric (edge router)--> ziti tunnel host (identity border-host)
         --tcp--> Border exporter-TLS listener on 127.0.0.1:42101 (host.v1 config)

The registry entry uses transport=direct_tcp, unchanged netclaw code.
"""
import asyncio
import os
import ssl
import sys
from contextlib import asynccontextmanager

import pytest

NETCLAW = os.environ.get("NETCLAW_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
if not os.environ.get("NETCLAW_ZITI_LAB"):
    pytest.skip("live OpenZiti lab: see labs/openziti/README.md (set NETCLAW_ZITI_LAB=1)", allow_module_level=True)
sys.path.insert(0, os.path.join(NETCLAW, "tests", "n2n"))
sys.path.insert(0, os.path.join(NETCLAW, "mcp-servers", "protocol-mcp"))

from bgp.federation import exporter_tls  # noqa: E402
from bgp.federation.endpoint_registry import validate_entry  # noqa: E402
from test_exporter_tls_168 import material  # noqa: E402,F401
from test_internal_transport import _service  # noqa: E402

BIND_PORT = 42101
DIAL_HOST = os.environ.get("ZITI_DIAL_HOST", "127.0.0.1")
DIAL_PORT = int(os.environ.get("ZITI_DIAL_PORT", "17180"))


@asynccontextmanager
async def ziti_pair(tmp_path, material):
    border = _service(tmp_path / 'border', 65001, '1.2.3.4', 'Border')
    member = _service(tmp_path / 'member', 65001, '1.2.3.4', 'Member')
    border.risk.set_role('border', risk_name='example', enabled_stacks='in2n')
    member.risk.set_role('member', risk_name='example', self_member_id='example/test')
    anchor, _ = border.risk.ensure_risk_ca()
    border.risk.hub_credential()
    registration = dict(id='members', direction='listen', service='in2n', profile='in2n-tls-exporter-v1',
                        transport='direct_tcp', address_ref='ziti-ncfed-in2n',
                        routing_host=DIAL_HOST, routing_port=DIAL_PORT,
                        tls_server_name='border.example.test', ca_file=material['ca'],
                        application_identity='example/border', application_trust=anchor,
                        bind_host='127.0.0.1', bind_port=BIND_PORT,
                        cert_file=material['cert'], key_file=material['key'])
    connections, peers = [], []

    async def accept(reader, writer):
        connections.append(writer)
        peers.append(writer.get_extra_info('peername'))
        await border.accept_internal(reader, writer, registration=registration, registry_revision=1)

    server = await exporter_tls.start_server(accept, '127.0.0.1', BIND_PORT,
                                             cert_file=material['cert'], key_file=material['key'])
    border._in2n_server = server
    dial = {k: v for k, v in registration.items() if k not in ('bind_host', 'bind_port', 'cert_file', 'key_file')}
    dial.update(direction='dial')
    validate_entry(registration, 2)
    validate_entry(dial, 2)
    try:
        yield border, member, dial, peers
    finally:
        for channel in list(border.member_channels.values()) + ([member.border_channel] if member.border_channel else []):
            await channel.close()
        for writer in connections:
            writer.close()
        server.close()
        await server.wait_closed()
        border.manager.close()
        member.manager.close()


async def dial(member, entry, token=''):
    return await member.dial_border(entry['routing_host'], entry['routing_port'],
                                    enrollment_token=token, registration=entry, registry_revision=1)


@pytest.mark.asyncio
async def test_strict_enrollment_and_reconnect_over_ziti(tmp_path, material):
    async with ziti_pair(tmp_path, material) as (border, member, entry, peers):
        result = await dial(member, entry, border.risk.issue_token()['token'])
        assert result['pinned']
        old = member.risk.self_cert_pem()
        assert member.border_channel.trusted and member.border_channel.attestation == 'possession'
        first = border.member_channels['example/test'].auth_binding
        assert first.startswith(b'netclaw-in2n-tls-exporter-v1\0')
        await member.border_channel.close()
        await asyncio.sleep(.2)
        result = await dial(member, entry)
        assert result['trusted'] and old == member.risk.self_cert_pem()
        assert first != border.member_channels['example/test'].auth_binding
        # Both connections reached the loopback-only listener through the local tunneler (or zrok share).
        print('border saw peers:', peers)
        assert len(peers) == 2 and all(peer[0] == '127.0.0.1' for peer in peers)


@pytest.mark.asyncio
async def test_wrong_tls_name_still_refused_over_ziti(tmp_path, material):
    """ziti carries bytes; netclaw's own TLS name check still bites end to end."""
    async with ziti_pair(tmp_path, material) as (border, member, entry, peers):
        # The path is open: a correct dial reaches the Border and is admitted.
        assert (await dial(member, entry, border.risk.issue_token()['token']))['pinned']
        await member.border_channel.close()
        await asyncio.sleep(.2)
        before = member.border_channel
        bad = dict(entry, tls_server_name='wrong.example.test')
        # Only the TLS name differs from the dial above; a TLS failure (not a connection error) proves the check bit.
        with pytest.raises(ssl.SSLError, match='strict TLS handshake'):
            await dial(member, bad)
        assert member.border_channel is before
