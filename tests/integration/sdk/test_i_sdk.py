"""
:mod:`tests.integration.sdk.test_i_sdk` module.

Test the public SDK and JSON Lines transport.

Notes
-----
Run shared cases and check framing, error envelopes, and request isolation.
"""

import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Self

import pytest
from jsonschema import Draft202012Validator

import modellang_core
from modellang_core import v1
from modellang_core.reasoning.routing import ENGINES, OPERATIONS
from modellang_core.sdk.protocol import METHODS, dispatch, serve
from tests import EXAMPLES, ROOT
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke, invoke_json

# SECTION: CONSTANTS


CASES = json.loads((ROOT / 'spec/sdk-v1-cases.json').read_text(encoding='utf8'))
SCHEMA = json.loads((ROOT / 'spec/sdk-v1.json').read_text(encoding='utf8'))
WIRE = Draft202012Validator(SCHEMA)
TINY = 'ontology: Tiny\nversion: 1\ndeclarations: implicit\nfacts:\n  - A is_a Point\n'
CHECK = dict(version=1, id='α', method='check', params={'source': TINY})

# Exercise malformed requests through the same Python and wire assertions.
REASONING = (EXAMPLES / 'reasoning.model').read_text(encoding='utf8')
INFERENCE_ERRORS = [
    (
        'prove',
        'entropy(Sunny) = 2 * probability(Sunny)',
        dict(engine='information'),
        'ENGINE_MISMATCH',
    ),
    ('prove', 'degree(Warm, 24) = probability(Sunny)', {}, 'ENGINE_MISMATCH'),
    ('evaluate', 'entropy(Sunny)', dict(world='Clear'), 'ENGINE_MISMATCH'),
    (
        'select',
        '?x where ?x is_a Square',
        dict(engine='modal'),
        'ENGINE_MISMATCH',
    ),
    ('evaluate', 'Sunny', dict(engine='modal'), 'ENGINE_MISMATCH'),
    ('prove', 'Sunny', dict(world='Missing'), 'MODEL_ERROR'),
    ('evaluate', 'entropy(', {}, 'MODEL_ERROR'),
    ('prove', 'Sunny', dict(engine='other'), 'INVALID_PARAMS'),
    ('prove', 'Sunny\nfacts:', {}, 'INVALID_PARAMS'),
    ('bad', 'Sunny', {}, 'INVALID_PARAMS'),
    ('prove', 'Sunny', dict(world='bad world'), 'INVALID_PARAMS'),
    ('evaluate', 'Sunny', {}, 'INVALID_PARAMS'),
    ('prove', 'Sunny', dict(source=TINY, engine='modal'), 'MISSING_CONTEXT'),
    ('evaluate', 'probability(Sunny)', dict(source=TINY), 'MISSING_CONTEXT'),
]
INVALID_QUESTIONS = [
    dict(method='ask', params=dict(source=TINY, goal=goal), error='INVALID_PARAMS')
    for goal in ('A is_a Point\n', '', 'x # comment', 'A is_a Point\n  - B is_a Point')
]
INVALID_REQUESTS = [
    dict(
        method='infer',
        params=dict(operation=op, expression=expr, source=REASONING) | opts,
        error=code,
    )
    for op, expr, opts, code in INFERENCE_ERRORS
]


# !SECTION


# SECTION: TESTS


class TestSDK:
    """Exercise the public SDK and JSON Lines transport."""

    def test_cli(self: Self) -> None:
        """Invoke the SDK through the CLI."""
        result = invoke_json(dict, 'sdk', source=json.dumps(CHECK) + '\n')
        assert result == dispatch(CHECK)
        assert 'usage: model sdk' in cli_output('sdk', '--help')
        cli_error('help', 'sdk')

    @pytest.mark.parametrize(
        ('fact', 'column', 'message'),
        [
            pytest.param(
                '???',
                5,
                "line 4: invalid atom '???' (isa is reserved)",
                id='syntax',
            ),
            pytest.param(
                'A is_a Point',
                12,
                'Tiny: Point: expected class, found undeclared name',
                id='resolution',
            ),
        ],
    )
    @pytest.mark.parametrize('imported', [False, True], ids=['stdin', 'import'])
    def test_diagnostic_location(
        self: Self,
        tmp_path: Path,
        imported: bool,
        fact: str,
        column: int,
        message: str,
    ) -> None:
        """
        Preserve diagnostics across Python, JSON Lines, and the CLI.

        Parameters
        ----------
        tmp_path : Path
            Directory for the importing document and its dependency.
        imported : bool
            Whether the invalid declaration originates in a dependency.
        fact : str
            Malformed fact or reference to an undeclared class.
        column : int
            One-based position of the offending token on line four.
        message : str
            Expected explanation before CLI formatting.
        """
        source = f'ontology: Tiny\nversion: 1\nfacts:\n  - {fact}\n'
        origin = '<stdin>'
        entry = '-'
        if imported:
            dependency = tmp_path / 'tiny.model'
            dependency.write_text(source, encoding='utf8')
            origin = str(dependency.resolve())
            root = tmp_path / 'root.model'
            root.write_text(
                'ontology: Root\nversion: 1\nimports:\n  tiny: tiny.model\n',
                encoding='utf8',
            )
            entry = str(root)
        params = {'file': entry} if imported else {'source': source}
        expected = {
            'code': 'MODEL_ERROR',
            'message': message,
            'path': origin,
            'line': 4,
            'column': column,
        }
        with pytest.raises(v1.SDKError) as failure:
            v1.check(**params)
        assert failure.value.as_dict() == expected

        request = CHECK | {'params': params}
        response = invoke_json(dict, 'sdk', source=json.dumps(request) + '\n')
        assert response == {'version': 1, 'id': 'α', 'error': expected}
        status, output, diagnostic = invoke(
            'prove',
            entry,
            source='' if imported else source,
        )
        assert (status, output) == (2, '')
        assert diagnostic.splitlines()[0] == f'{origin}:4:{column}: E001 {message}'

    @pytest.mark.skipif(shutil.which('node') is None, reason='Requires Node.js')
    def test_enterprise_clients(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Compare both clients' complete decisions on the synthetic orders.

        Parameters
        ----------
        tmp_path : Path
            Isolated client project without a registry or live business data.
        """
        example = EXAMPLES / 'enterprise'
        for suffix in ('py', 'mjs', 'model'):
            shutil.copyfile(example / f'orders.{suffix}', tmp_path / f'orders.{suffix}')
        package = tmp_path / 'node_modules/@dagitali/model'
        package.mkdir(parents=True)
        for name in ('package.json', 'index.mjs'):
            shutil.copyfile(ROOT / 'sdk/node' / name, package / name)

        env = os.environ.copy()
        env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env['PATH']
        env['MODEL_SERVICE_TOKEN'] = 'synthetic-test-marker'
        answers = []
        for cmd in ([sys.executable, 'orders.py'], ['node', 'orders.mjs']):
            run = subprocess.run(
                cmd,
                cwd=tmp_path,
                env=env,
                capture_output=True,
                check=True,
                encoding='utf8',
                timeout=60,
            )
            assert not run.stderr
            assert env['MODEL_SERVICE_TOKEN'] not in run.stdout
            assert str(tmp_path) not in run.stdout
            answers.append(json.loads(run.stdout))
        python, node = answers
        assert python == node
        assert [row['status'] for row in python] == ['PROVED', 'UNKNOWN', 'DISPROVED']
        for row, order in zip(python, ('Alpha', 'Beta', 'Gamma'), strict=True):
            assert row['expression'] == f'{order} is_a ReleaseCandidate'
            assert row['engines'] == ['logic']
            assert row['evidence'][0]['explanation']
            assert 'source' not in row and 'file' not in row
        proof = python[0]['evidence'][0]['explanation']
        assert all(
            term in proof for term in ('paid order', 'inspected order', 'by release')
        )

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

    def test_file_import(self: Self) -> None:
        """Resolve imported files for SDK requests."""
        path = EXAMPLES / 'math/category.model'
        assert v1.check(file=path)['valid']
        with pytest.raises(
            v1.SDKError,
            match='imports require an input file path',
        ) as error:
            v1.check(path.read_text(encoding='utf8'))
        assert error.value.code == 'MODEL_ERROR'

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

    def test_isolation(self: Self) -> None:
        """Keep independent requests isolated."""
        changed = TINY.replace('Point', 'Line')
        assert v1.ask('A is_a Point', source=TINY)['status'] == 'PROVED'
        assert v1.ask('A is_a Point', source=changed)['status'] == 'UNKNOWN'

    @pytest.mark.parametrize(
        ('target', 'verdict', 'exit_code', 'explanation'),
        [
            pytest.param(
                'Square',
                'PROVED',
                0,
                'Goal — Tile is a square\n1. Given Tile is a square.\n'
                'Therefore Tile is a square.',
                id='fact',
            ),
            pytest.param(
                'Circle',
                'DISPROVED',
                1,
                'Goal — Tile is not a circle\n1. Given Tile is not a circle.\n'
                'Therefore Tile is not a circle.',
                id='explicit-negation',
            ),
            pytest.param(
                'Blue',
                'UNKNOWN',
                1,
                'The available facts and rules do not establish Tile is a Blue. '
                'The opposite has not been proved either.',
                id='missing-evidence',
            ),
        ],
    )
    def test_proof_outcome(
        self: Self,
        target: str,
        verdict: str,
        exit_code: int,
        explanation: str,
    ) -> None:
        """
        Compare the same ground goal across Python, JSON Lines, and the CLI.

        Parameters
        ----------
        target : str
            Class queried for the tile.
        verdict : str
            Expected SDK status and CLI verdict.
        exit_code : int
            Process status for the single proof obligation.
        explanation : str
            Complete SDK explanation for the goal.
        """
        source = (
            'ontology: Shapes\nversion: 1\ndeclarations: implicit\nfacts:\n'
            '  - Tile is_a Square\n  - ¬Tile is_a Circle\n'
        )
        goal = f'Tile is_a {target}'
        expected = {'ontology': 'Shapes', 'status': verdict, 'explanation': explanation}
        assert v1.ask(goal, source=source) == expected
        request = CHECK | {'method': 'ask', 'params': {'goal': goal, 'source': source}}
        response = invoke_json(dict, 'sdk', source=json.dumps(request) + '\n')
        assert response == {'version': 1, 'id': 'α', 'result': expected}

        output = cli_output(
            'prove',
            '-',
            source=f'{source}proofs:\n  - {goal}\n',
            expected=exit_code,
        )
        assert output.splitlines()[1] == f'{verdict} Tile is a {target}'

    def test_public_api(self: Self) -> None:
        """Check the public SDK surface."""
        assert CASES, 'The shared SDK contract must contain examples'
        assert v1.API_VERSION == 1
        for key in ('parse', 'close', 'verify', 'dump_ir', 'serialize'):
            assert getattr(v1, key) is getattr(modellang_core, key)

    def test_schema(self: Self) -> None:
        """Keep the wire vocabulary aligned with dispatch and routing."""
        Draft202012Validator.check_schema(SCHEMA)
        definitions = SCHEMA['$defs']
        requests = definitions['request']['oneOf']
        assert {item['$ref'] for item in requests} == {
            f'#/$defs/{method}' for method in METHODS
        }
        for variant in definitions['infer']['properties']['params']['oneOf']:
            fields = variant['properties']
            assert set(fields['operation']['enum']) == set(OPERATIONS)
            assert set(fields['engine']['enum']) == {'auto', *ENGINES}

    def test_schema_engines(self: Self) -> None:
        """Reject impossible engine lists in otherwise valid results."""
        for case in CASES:
            result = case.get('expected', {})
            if result.get('operation') in ('select', 'evaluate'):
                reply = dict(version=1, id='1', result=result)
                WIRE.validate(reply)
                assert not WIRE.is_valid(
                    reply | {'result': result | {'engines': ['modal']}},
                )

    def test_schema_rejections(self: Self) -> None:
        """Reject invalid questions, world names, and zero-based positions."""
        for case in INVALID_QUESTIONS:
            assert not WIRE.is_valid(
                CHECK | {'method': 'ask', 'params': case['params']},
            )
        params = dict(source=TINY, operation='prove', expression='P', world='bad world')
        assert not WIRE.is_valid(CHECK | {'method': 'infer', 'params': params})
        for coordinate in ('line', 'column'):
            error = {'code': 'MODEL_ERROR', 'message': 'invalid', coordinate: 0}
            assert not WIRE.is_valid(dict(id='1', version=1, error=error))

    @pytest.mark.parametrize(
        'case',
        CASES + INVALID_QUESTIONS + INVALID_REQUESTS,
        ids=[f'{case['method']}-{i}' for i, case in enumerate(CASES)]
        + ['trailing-newline', 'empty-goal', 'comment', 'multiline-goal']
        + [f'{op}-{code}-{expr}' for op, expr, _, code in INFERENCE_ERRORS],
    )
    def test_shared_cases(
        self: Self,
        case: dict[str, Any],
    ) -> None:
        """
        Check valid and rejected requests through Python and the wire protocol.

        Parameters
        ----------
        case : dict
            Method, parameters, and expected result or diagnostic.
        """
        params = case['params'].copy()
        if 'file' in params:
            params['file'] = str(ROOT / params['file'])
        method = case['method']
        operation = getattr(v1, method)
        request = dict(version=1, id='α', method=method, params=params)
        if case.get('error') != 'INVALID_PARAMS':
            WIRE.validate(request)
        response = dispatch(request)
        WIRE.validate(response)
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


# !SECTION
