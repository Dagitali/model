"""
:mod:`tests.integration.sdk.test_i_mcp` module.

Check the bounded mcp interface.
"""

import io
import json
from typing import Self

from modellang_core.sdk.mcp import PROTOCOL, serve

# SECTION: TESTS


class TestTools:
    """Check handshake, tool discovery, calls, and cancellation."""

    def test_session(self: Self) -> None:
        """
        Ensure only initialized clients can use inline tools.
        """
        params = {
            'name': 'check',
            'arguments': {'source': 'ontology: Sample\nclasses:\n  - Shape\n'},
        }
        messages = [
            dict(
                id=0,
                method='initialize',
                params={
                    'protocolVersion': PROTOCOL,
                    'capabilities': {},
                    'clientInfo': {'name': 'test', 'version': '1'},
                },
            ),
            dict(method='notifications/initialized'),
            dict(id=1, method='tools/list'),
            dict(id=2, method='tools/call', params=params),
            dict(
                id=3,
                method='tools/call',
                params={'name': 'ask', 'arguments': {'file': 'secret'}},
            ),
            dict(id=4, method='tools/call', params=params),
            dict(method='notifications/cancelled', params={'requestId': 4}),
            dict(id=5, method='ping'),
        ]
        source = io.BytesIO(
            b''.join(
                json.dumps({'jsonrpc': '2.0', **m}).encode() + b'\n' for m in messages
            ),
        )
        out = io.BytesIO()
        serve(source, out)
        rows = {
            r['id']: r['result'] for r in map(json.loads, out.getvalue().splitlines())
        }
        assert set(rows) == {0, 1, 2, 3, 5}
        assert rows[0]['protocolVersion'] == PROTOCOL
        assert {t['name'] for t in rows[1]['tools']} == {
            'check',
            'ask',
            'select',
            'infer',
        }
        assert rows[2]['structuredContent']['result']['valid']
        assert rows[3]['isError']
        assert rows[5] == {}


# !SECTION
