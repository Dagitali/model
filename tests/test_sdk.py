"""
:mod:`tests.test_sdk` module.

Test the public SDK and JSON Lines transport.

Notes
-----
Run shared cases and check framing, error envelopes and request isolation.
"""

import io
import json
from pathlib import Path
from unittest import TestCase

import modellang_core
from modellang_core import v1
from modellang_core.protocol import dispatch, serve
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / 'spec/sdk-v1-cases.json').read_text(encoding='utf8'))


# !SECTION


# SECTION: FIXTURES


def request():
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


class SDKTests(TestCase):
    """Exercise the public SDK and JSON Lines transport."""

    def test_public_api(self):
        """Check the public SDK surface."""
        self.assertEqual(v1.API_VERSION, 1)
        for key in ('parse', 'close', 'verify', 'dump_ir', 'serialize'):
            self.assertIs(getattr(v1, key), getattr(modellang_core, key))

    def test_shared_cases(self):
        """Run the shared SDK examples."""
        for i, case in enumerate(CASES):
            with self.subTest(i=i):
                params = case['params'].copy()
                if 'file' in params:
                    params['file'] = str(ROOT / params['file'])
                op = getattr(v1, case['method'])
                response = dispatch(
                    dict(request(), method=case['method'], params=params),
                )
                self.assertEqual(response['id'], 'α')
                if 'error' in case:
                    with self.assertRaises(v1.SDKError) as exc:
                        op(**params)
                    self.assertEqual(exc.exception.code, case['error'])
                    self.assertEqual(response['error'], exc.exception.as_dict())
                else:
                    result = op(**params)
                    self.assertEqual(result, response['result'])
                    if case['method'] == 'ask':
                        self.assertTrue(result.pop('explanation'))
                    self.assertEqual(result, case['expected'])

    def test_framing(self):
        """Check JSON Lines message boundaries."""
        valid = json.dumps(request()).encode()
        data = b'\xff\n{"x":1,"x":2}\nNaN\n[]\n' + valid + b'\r\n' + valid
        out = io.StringIO()
        serve(io.BytesIO(data), out)
        messages = list(map(json.loads, out.getvalue().splitlines()))
        self.assertEqual(len(messages), 6)
        self.assertEqual(
            [m['error']['code'] for m in messages[:4]],
            ['INVALID_JSON'] * 3 + ['INVALID_REQUEST'],
        )
        self.assertEqual(messages[-1], messages[-2])
        self.assertTrue(messages[-1]['result']['valid'])

    def test_envelope(self):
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
            self.assertEqual(
                dispatch(dict(request(), **override))['error']['code'],
                code,
            )

    def test_cli(self):
        """Invoke the SDK through the CLI."""
        code, out, err = invoke('sdk', source=json.dumps(request()) + '\n')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(json.loads(out), dispatch(request()))
        self.assertIn('usage: model sdk', invoke('sdk', '--help')[1])
        self.assertEqual(invoke('help', 'sdk')[0], 2)

    def test_input_guard(self):
        """Reject invalid input combinations."""
        for goal in (
            'A is_a Point\n',
            '',
            'x # comment',
            'A is_a Point\n  - B is_a Point',
        ):
            with self.assertRaises(v1.SDKError):
                v1.ask(goal, **CASES[0]['params'])

    def test_isolation(self):
        """Keep independent requests isolated."""
        source = CASES[0]['params']['source']
        self.assertEqual(v1.ask('A is_a Point', source=source)['status'], 'PROVED')
        self.assertEqual(
            v1.ask('A is_a Point', source=source.replace('Point', 'Line'))['status'],
            'UNKNOWN',
        )

    def test_file_import(self):
        """Resolve imported files for SDK requests."""
        self.assertTrue(v1.check(file=ROOT / 'examples/math/category.model')['valid'])
        with self.assertRaises(v1.SDKError):
            v1.check((ROOT / 'examples/math/category.model').read_text(encoding='utf8'))


# !SECTION
