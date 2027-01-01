"""
:mod:`tests.unit.sdk.test_u_protocol` module.

Test SDK request validation and recovery between messages.
"""

import json
from io import StringIO
from typing import Self
from unittest.mock import Mock, patch

import pytest

from modellang_core.sdk.protocol import METHODS, _object, serve

# SECTION: TESTS


class TestSDKProtocol:
    """Exercise the SDK protocol."""

    def test_duplicate_key(self: Self) -> None:
        """Reject duplicate object keys instead of overwriting values."""
        with pytest.raises(ValueError, match='duplicate key'):
            _object([('method', 'ask'), ('method', 'check')])

    def test_recover_after_engine_error(self: Self) -> None:
        """Hide internal errors and process the next request independently."""
        check, argument = METHODS['check']
        operation = Mock(
            spec=check,
            side_effect=[RuntimeError('private detail'), {}],
        )
        params = {'source': 'ontology: Demo'}
        requests = [
            json.dumps(dict(version=1, id=key, method='check', params=params))
            for key in ('first', 'second')
        ]
        output = StringIO()
        with patch.dict(METHODS, check=(operation, argument)):
            serve(requests, output)

        failed, recovered = map(json.loads, output.getvalue().splitlines())
        assert failed['id'] == 'first'
        assert failed['error']['code'] == 'INTERNAL_ERROR'
        assert 'private detail' not in output.getvalue()
        assert recovered == {'version': 1, 'id': 'second', 'result': {}}


# !SECTION
