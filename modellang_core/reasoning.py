"""Typed requests and evidence shared by the CLI, REPL and SDK v1."""

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from typing import Literal

from . import fuzzy, modal, probability
from .certificates import checked
from .conversation import answer
from .diagnostics import error
from .information import MEASURES
from .logic import ID, close, matches
from .repl import Repl

ENGINES = ('logic', 'modal', 'probability', 'causal', 'information', 'fuzzy')
OPERATIONS = ('prove', 'select', 'evaluate')


class SDKError(ValueError):
    """A request or model diagnostic with a stable machine-readable code."""

    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details

    def as_dict(self):
        return {'code': self.code, 'message': str(self), **self.details}


@dataclass(frozen=True)
class Request:
    operation: Literal['prove', 'select', 'evaluate']
    expression: str
    engine: str = 'auto'
    world: str | None = None

    def route(self):
        if self.operation not in OPERATIONS or self.engine not in ('auto', *ENGINES):
            raise SDKError(
                'INVALID_PARAMS',
                'expected prove, select or evaluate and a known engine',
            )
        s = self.expression
        if not isinstance(s, str) or not s.strip() or s.splitlines() != [s] or '#' in s:
            raise SDKError(
                'INVALID_PARAMS', 'expected one nonempty expression without comments'
            )
        if self.world is not None and (
            not isinstance(self.world, str) or not re.fullmatch(ID, self.world)
        ):
            raise SDKError('INVALID_PARAMS', 'expected a world identifier')
        if self.operation == 'select':
            engines = ['logic']
        else:
            calls = re.findall(rf'\b({probability.FUNCTIONS})\(', s)
            engines = []
            for fn in calls:
                kind = (
                    'information'
                    if fn in MEASURES
                    else 'causal'
                    if fn in ('effect', 'adjusted', 'causal')
                    else 'probability'
                )
                if kind not in engines:
                    engines.append(kind)
            if fuzzy.relevant(s):
                if engines:
                    raise SDKError(
                        'ENGINE_MISMATCH',
                        'membership and probability require separate expressions',
                    )
                engines = ['fuzzy']
            if not engines:
                if (
                    self.world
                    or self.engine == 'modal'
                    or (
                        self.engine == 'auto'
                        and re.search(
                            r'\b(?:knows|believes|necessarily|possibly|impossibly|contingently|actually)\b|[□◇@]|\[\]|<>',
                            s,
                        )
                    )
                ):
                    engines = ['modal']
                elif self.operation == 'prove':
                    engines = ['logic']
                else:
                    raise SDKError(
                        'INVALID_PARAMS',
                        'evaluate requires a supported numeric function',
                    )
        if self.world and engines != ['modal']:
            raise SDKError('ENGINE_MISMATCH', 'world applies only to a modal proof')
        if engines == ['modal'] and self.operation != 'prove':
            raise SDKError('ENGINE_MISMATCH', 'modal formulas require prove')
        if self.engine != 'auto' and engines != [self.engine]:
            raise SDKError(
                'ENGINE_MISMATCH',
                f'requested {self.engine}, expression requires ' + ', '.join(engines),
            )
        return engines


@dataclass(frozen=True)
class Result:
    ontology: str
    operation: str
    expression: str
    engines: list[str]
    status: str
    method: str
    evidence: list[dict]
    value: str | None = None
    columns: list[str] | None = None
    rows: list[list[str]] | None = None

    def export(self):
        return {k: v for k, v in asdict(self).items() if v is not None}


def _logic(text, path, method, arg):
    program, request = Repl.request(
        text, 'prove' if method == 'ask' else 'select', arg, path
    )
    name, facts, rules, _ = program
    if method == 'ask':
        status, explanation = answer(program, request)
        return {'ontology': name, 'status': status, 'explanation': explanation}
    cols, body = request[1]
    if 'formulas' in getattr(facts, 'schema', {}):
        from .prover import Prover

        rows = Prover(facts, rules).query(cols, body)
    else:
        _, index = close(facts, rules)
        rows = {tuple(env[c] for c in cols) for env, _ in matches(body, index)}
    return {
        'ontology': name,
        'columns': list(cols),
        'rows': [list(row) for row in sorted(rows)],
    }


def execute(request: Request, text: str, path=None) -> Result:
    engines = request.route()
    op, s = request.operation, request.expression.strip()
    proof = op == 'prove'
    try:
        if engines == ['logic']:
            raw = _logic(text, path, 'ask' if proof else 'select', s)
            head = (raw['ontology'], op, s, engines)
            if proof:
                return Result(
                    *head,
                    raw['status'],
                    'logical entailment',
                    [dict(explanation=raw['explanation'])],
                )
            return Result(
                *head,
                'ANSWERED',
                'logical projection',
                [dict(matches=len(raw['rows']))],
                columns=raw['columns'],
                rows=raw['rows'],
            )
        name, facts, _, _ = checked(text, path)
        head = (name, op, s, engines)
        schema = getattr(facts, 'schema', {})
        scope = schema.get('namespace', name)
        if engines == ['modal']:
            frame = schema.get('modal', {}).get(scope)
            if not frame:
                raise SDKError('MISSING_CONTEXT', 'a modal frame is required')
            raw = modal.query(frame, request.world or frame['actual'], s)
            return Result(*head, raw.pop('status'), 'modal entailment', [raw])
        if engines == ['fuzzy']:
            data = schema.get('fuzzy', {}).get(scope)
            if not data:
                raise SDKError('MISSING_CONTEXT', 'a fuzzy block is required')
            raw = fuzzy.result(data['sets'], s, proof)
        else:
            if scope not in schema.get('probability', {}):
                if (
                    proof
                    and engines == ['probability']
                    and not schema.get('modal', {}).get(scope)
                ):
                    engine = probability.Engine(
                        dict(weights={}, variables={}, bayesian={}), None
                    )
                else:
                    raise SDKError('MISSING_CONTEXT', 'a probability model is required')
            else:
                engine = probability.engine(schema, scope)
            raw = engine.result(s, proof)
        return Result(
            *head,
            raw.get('status', 'EVALUATED'),
            raw['method'] if len(engines) == 1 else 'exact combined expression',
            raw['trace'],
            value=None if proof else raw['value'],
        )
    except SDKError:
        raise
    except (ValueError, OSError, RecursionError) as exc:
        d = error(exc, text, path)
        raise SDKError(
            'MODEL_ERROR', d.message, line=d.line, column=d.column, path=d.path
        ) from exc


def render(result):
    label = result['status'] + ' [' + ', '.join(result['engines']) + ']'
    lines = [label + ' ' + result['expression']]
    if 'value' in result:
        lines[0] += ' = ' + result['value']
    if 'columns' in result:
        lines.extend(' | '.join(row) for row in [result['columns'], *result['rows']])
    lines.append('Method: ' + result['method'])
    for step in result['evidence']:
        lines.append(step.get('explanation') or json.dumps(step, ensure_ascii=False))
    return '\n'.join(lines)


def command(argv, session=None):
    from .v1 import infer

    class Parser(argparse.ArgumentParser):
        def error(self, message):
            if '--json' in argv:
                self.exit(
                    2,
                    json.dumps({'error': SDKError('INVALID_PARAMS', message).as_dict()})
                    + '\n',
                )
            super().error(message)

    parser = Parser(
        prog=':infer' if session else 'model infer',
        description='Prove, select or evaluate with shared evidence.',
    )
    subs = parser.add_subparsers(dest='operation', required=True)
    for op in OPERATIONS:
        sub = subs.add_parser(
            op,
            help={
                'prove': 'test a claim',
                'evaluate': 'compute a value',
                'select': 'project matching rows',
            }[op],
        )
        if not session:
            sub.add_argument('file')
        sub.add_argument('expression', nargs='+')
        sub.add_argument(
            '--engine', default='auto', help='auto or ' + ', '.join(ENGINES)
        )
        sub.add_argument('--world', help='world for a modal proof')
        sub.add_argument(
            '--json',
            action='store_true',
            help='write a structured result or diagnostic',
        )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code
    try:
        request = Request(
            args.operation, ' '.join(args.expression), args.engine, args.world
        )
        if session:
            result = execute(request, session.source, session.path).export()
        else:
            result = infer(**asdict(request), file=args.file)
    except SDKError as exc:
        print(
            json.dumps({'error': exc.as_dict()}) if args.json else f'{exc.code}: {exc}',
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, ensure_ascii=False) if args.json else render(result))
    return int(args.operation == 'prove' and result['status'] != 'PROVED')
