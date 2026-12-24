"""
:mod:`tests.integration.test_i_sdk` module.

Test the public SDK and JSON Lines transport.

Notes
-----
Run shared cases and check framing, error envelopes and request isolation.
"""

import io
import json
from pathlib import Path
from typing import Self

import pytest

import modellang_core
from modellang_core import v1
from modellang_core.protocol import dispatch, serve
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / 'spec/sdk-v1-cases.json').read_text(encoding='utf8'))


# !SECTION


# SECTION: FIXTURES


def request() -> dict[str, object]:
    """
    Construct a versioned check request with a Unicode identifier.

    Returns
    -------
    dict
        Request ready for JSON serialization.
    """
    return {'version': 1, 'id': 'α', 'method': 'check', 'params': CASES[0]['params']}


# !SECTION


# SECTION: TESTS


class TestSDK:
    """Exercise the public SDK and JSON Lines transport."""

    def test_public_api(self: Self) -> None:
        """Check the public SDK surface."""
        assert v1.API_VERSION == 1
        for key in ('parse', 'close', 'verify', 'dump_ir', 'serialize'):
            assert getattr(v1, key) is getattr(modellang_core, key)

    def test_shared_cases(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Run the shared SDK examples.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for i, case in enumerate(CASES):
            with subtests.test(i=i):
                params = case['params'].copy()
                if 'file' in params:
                    params['file'] = str(ROOT / params['file'])
                op = getattr(v1, case['method'])
                response = dispatch(
                    dict(request(), method=case['method'], params=params),
                )
                assert response['id'] == 'α'
                if 'error' in case:
                    with pytest.raises(v1.SDKError) as exc:
                        op(**params)
                    assert exc.value.code == case['error']
                    assert response['error'] == exc.value.as_dict()
                else:
                    result = op(**params)
                    assert result == response['result']
                    if case['method'] == 'ask':
                        assert result.pop('explanation')
                    assert result == case['expected']

    def test_framing(self: Self) -> None:
        """Check JSON Lines message boundaries."""
        valid = json.dumps(request()).encode()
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
        for override, code in [
            ({'version': True}, 'UNSUPPORTED_VERSION'),
            ({'version': 2}, 'UNSUPPORTED_VERSION'),
            ({'method': 'delete'}, 'UNKNOWN_METHOD'),
            ({'id': None}, 'INVALID_REQUEST'),
            ({'extra': 1}, 'INVALID_REQUEST'),
            ({'params': {}}, 'INVALID_PARAMS'),
            ({'params': {'source': None}}, 'INVALID_PARAMS'),
        ]:
            assert dispatch(dict(request(), **override))['error']['code'] == code

    def test_cli(self: Self) -> None:
        """Invoke the SDK through the CLI."""
        code, out, err = invoke('sdk', source=json.dumps(request()) + '\n')
        assert (code, err) == (0, '')
        assert json.loads(out) == dispatch(request())
        assert 'usage: model sdk' in invoke('sdk', '--help')[1]
        assert invoke('help', 'sdk')[0] == 2

    def test_input_guard(self: Self) -> None:
        """Reject invalid input combinations."""
        for goal in (
            'A is_a Point\n',
            '',
            'x # comment',
            'A is_a Point\n  - B is_a Point',
        ):
            with pytest.raises(v1.SDKError):
                v1.ask(goal, **CASES[0]['params'])

    def test_isolation(self: Self) -> None:
        """Keep independent requests isolated."""
        source = CASES[0]['params']['source']
        assert v1.ask('A is_a Point', source=source)['status'] == 'PROVED'
        assert (
            v1.ask('A is_a Point', source=source.replace('Point', 'Line'))['status']
            == 'UNKNOWN'
        )

    def test_file_import(self: Self) -> None:
        """Resolve imported files for SDK requests."""
        assert v1.check(file=ROOT / 'examples/math/category.model')['valid']
        with pytest.raises(v1.SDKError):
            v1.check((ROOT / 'examples/math/category.model').read_text(encoding='utf8'))


# !SECTION
