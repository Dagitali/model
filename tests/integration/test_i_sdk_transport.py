"""
:mod:`tests.integration.test_i_sdk_transport` module.

Test inference results across the SDK transport.

Notes
-----
An empty projection must survive the JSON round trip as an empty list.
"""

import io
import json
from typing import Self

from modellang_core import v1
from modellang_core.sdk.protocol import serve

# SECTION: TESTS


class TestSDKTransport:
    """Exercise inference results across the SDK transport."""

    def test_empty_projection(self: Self) -> None:
        """Preserve empty projections through the SDK transport."""
        params = {
            'operation': 'select',
            'expression': '?x where ?x is_a Shape',
            'source': 'ontology: Sample\nclasses:\n  - Shape\n',
        }
        request = dict(id='1', version=1, method='infer', params=params)
        stream = io.StringIO()
        serve([json.dumps(request).encode()], stream)
        result = json.loads(stream.getvalue())['result']
        assert result == v1.infer(
            'select',
            params['expression'],
            source=params['source'],
        )
        assert result['rows'] == []
        assert 'value' not in result


# !SECTION
