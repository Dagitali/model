"""
:mod:`tests.integration.test_i_sdk` module.

Test the public SDK and JSON Lines transport.

Notes
-----
Run shared cases and check framing, error envelopes and request isolation.
"""

import io
import json
from typing import Any, Self

import pytest

import modellang_core
from modellang_core import v1
from modellang_core.protocol import dispatch, serve
from tests import EXAMPLES, ROOT
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke_json

# SECTION: CONSTANTS


CASES = json.loads((ROOT / 'spec/sdk-v1-cases.json').read_text(encoding='utf8'))
TINY = 'ontology: Tiny\nversion: 1\ndeclarations: implicit\nfacts:\n  - A is_a Point\n'
CHECK = dict(version=1, id='α', method='check', params={'source': TINY})


# !SECTION


# SECTION: TESTS


class TestSDK:
    """Exercise the public SDK and JSON Lines transport."""

    def test_public_api(self: Self) -> None:
        """Check the public SDK surface."""
        assert v1.API_VERSION == 1
        for key in ('parse', 'close', 'verify', 'dump_ir', 'serialize'):
            assert getattr(v1, key) is getattr(modellang_core, key)

    @pytest.mark.parametrize(
        'case',
        [
            pytest.param(case, id=f'{case['method']}-{i}')
            for i, case in enumerate(CASES)
        ],
    )
    def test_shared_cases(
        self: Self,
        case: dict[str, Any],
    ) -> None:
        """
        Check each shared example against both Python and the wire protocol.

        Parameters
        ----------
        case : dict
            Method, parameters and expected result or diagnostic.
        """
        params = case['params'].copy()
        if 'file' in params:
            params['file'] = str(ROOT / params['file'])
        method = case['method']
        operation = getattr(v1, method)
        response = dispatch(dict(version=1, id='α', method=method, params=params))
        assert response['id'] == 'α'
        if 'error' in case:
            with pytest.raises(v1.SDKError) as failure:
                operation(**params)
            assert failure.value.code == case['error']
            assert response['error'] == failure.value.as_dict()
            return

        result = operation(**params)
        expected = case['expected']
        if method == 'ask':
            assert result['explanation']
            expected = expected | {'explanation': result['explanation']}
        assert result == response['result'] == expected

    def test_framing(self: Self) -> None:
        """Check JSON Lines message boundaries."""
        valid = json.dumps(CHECK).encode()
        data = b'\xff\n{"x":1,"x":2}\nNaN\n[]\n' + valid + b'\r\n' + valid
        out = io.StringIO()
        serve(io.BytesIO(data), out)
        messages = list(map(json.loads, out.getvalue().splitlines()))
        assert len(messages) == 6
        assert [m['error']['code'] for m in messages[:4]] == ['INVALID_JSON'] * 3 + [
            'INVALID_REQUEST',
        ]
        assert messages[-1] == messages[-2]
        assert messages[-1]['result']['valid']

    def test_envelope(self: Self) -> None:
        """Validate the request and response envelopes."""
        cases: list[tuple[dict[str, object], str]] = [
            ({'version': True}, 'UNSUPPORTED_VERSION'),
            ({'version': 2}, 'UNSUPPORTED_VERSION'),
            ({'method': 'delete'}, 'UNKNOWN_METHOD'),
            ({'id': None}, 'INVALID_REQUEST'),
            ({'extra': 1}, 'INVALID_REQUEST'),
            ({'params': {}}, 'INVALID_PARAMS'),
            ({'params': {'source': None}}, 'INVALID_PARAMS'),
        ]
        for override, code in cases:
            error = checked_field(dispatch(CHECK | override), 'error', dict)
            assert error['code'] == code

    def test_cli(self: Self) -> None:
        """Invoke the SDK through the CLI."""
        result = invoke_json(dict, 'sdk', source=json.dumps(CHECK) + '\n')
        assert result == dispatch(CHECK)
        assert 'usage: model sdk' in cli_output('sdk', '--help')
        cli_error('help', 'sdk')

    def test_input_guard(self: Self) -> None:
        """Reject invalid input combinations."""
        for goal in (
            'A is_a Point\n',
            '',
            'x # comment',
            'A is_a Point\n  - B is_a Point',
        ):
            with pytest.raises(v1.SDKError) as failure:
                v1.ask(goal, source=TINY)
            assert failure.value.code == 'INVALID_PARAMS'

    def test_isolation(self: Self) -> None:
        """Keep independent requests isolated."""
        changed = TINY.replace('Point', 'Line')
        assert v1.ask('A is_a Point', source=TINY)['status'] == 'PROVED'
        assert v1.ask('A is_a Point', source=changed)['status'] == 'UNKNOWN'

    def test_file_import(self: Self) -> None:
        """Resolve imported files for SDK requests."""
        assert v1.check(file=EXAMPLES / 'math/category.model')['valid']
        with pytest.raises(v1.SDKError):
            v1.check((EXAMPLES / 'math/category.model').read_text(encoding='utf8'))


# !SECTION
