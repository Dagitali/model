"""
:mod:`modellang_core.reasoning` module.

Typed requests and evidence shared by the CLI, REPL and SDK v1.
"""

import argparse
import json
import re
import sys
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import NoReturn, cast

from . import fuzzy, modal, probability
from .certificates import checked
from .contracts import AskResult, InferResult, Operation, SelectResult
from .conversation import answer
from .diagnostics import error
from .information import MEASURES
from .logic import ID, Atom, close, matches
from .repl import Repl

# SECTION: CONSTANTS


ENGINES = ('logic', 'modal', 'probability', 'causal', 'information', 'fuzzy')
OPERATIONS = ('prove', 'select', 'evaluate')


# !SECTION


# SECTION: ERRORS


class SDKError(ValueError):
    """A request or model diagnostic with a stable machine-readable code."""

    def __init__(
        self: 'SDKError',
        code: str,
        message: str,
        **details: object,
    ) -> None:
        """
        Preserve a machine-readable failure with its context.

        Parameters
        ----------
        code : str
            Stable SDK diagnostic identifier.
        message : str
            Readable failure description.
        **details : object
            Additional fields such as source coordinates.
        """
        super().__init__(message)
        self.code = code
        self.details = details

    def as_dict(
        self: 'SDKError',
    ) -> dict[str, object]:
        """
        Serialize the diagnostic for the wire protocol.

        Returns
        -------
        dict
            Code, message and available context.
        """
        return {'code': self.code, 'message': str(self), **self.details}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Request:
    """
    An expression and optional constraints on engine selection.

    Attributes
    ----------
    operation : Operation
        Requested inference operation.
    expression : str
        Expression submitted for evaluation.
    engine : str
        Requested reasoning engine.
    world : str or None
        Modal world in which to interpret the expression.
    """

    operation: Operation
    expression: str
    engine: str = 'auto'
    world: str | None = None

    def route(
        self: 'Request',
    ) -> list[str]:
        """
        Validate the request and choose compatible engines.

        Returns
        -------
        list of str
            Required engines in evaluation order.

        Raises
        ------
        SDKError
            If the request or engine constraint is invalid.
        """
        if self.operation not in OPERATIONS or self.engine not in ('auto', *ENGINES):
            raise SDKError(
                'INVALID_PARAMS',
                'expected prove, select or evaluate and a known engine',
            )
        s = self.expression
        if not isinstance(s, str) or not s.strip() or s.splitlines() != [s] or '#' in s:
            raise SDKError(
                'INVALID_PARAMS',
                'expected one nonempty expression without comments',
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
                            r'\b(?:knows|believes|necessarily|possibly|'
                            r'impossibly|contingently|actually)\b|[□◇@]|\[\]|<>',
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
    """
    Engine evidence with fields specific to the requested operation.

    Attributes
    ----------
    ontology : str
        Name declared by the entry ontology.
    operation : Operation
        Requested inference operation.
    expression : str
        Expression submitted for evaluation.
    engines : list[str]
        Reasoning engines involved in the request.
    status : str
        Verdict or calculation status.
    method : str
        Procedure used to obtain the result.
    evidence : list[dict[str, object]]
        Records supporting the reported outcome.
    value : str or None
        Computed value in its external string representation.
    columns : list[str] or None
        Projected variable names in result order.
    rows : list[list[str]] or None
        Matching MODEL tokens in column order.
    """

    ontology: str
    operation: Operation
    expression: str
    engines: list[str]
    status: str
    method: str
    evidence: list[dict[str, object]]
    value: str | None = None
    columns: list[str] | None = None
    rows: list[list[str]] | None = None

    def export(
        self: 'Result',
    ) -> InferResult:
        """
        Export an inference without unused optional keys.

        Returns
        -------
        InferResult
            Wire fields, including empty projections when present.
        """
        data: InferResult = {
            'ontology': self.ontology,
            'operation': self.operation,
            'expression': self.expression,
            'engines': self.engines,
            'status': self.status,
            'method': self.method,
            'evidence': self.evidence,
        }
        if self.value is not None:
            data['value'] = self.value
        if self.columns is not None:
            data['columns'] = self.columns
        if self.rows is not None:
            data['rows'] = self.rows
        return deepcopy(data)


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _logic(
    text: str,
    path: Path | None,
    method: str,
    arg: str,
) -> AskResult | SelectResult:
    """
    Evaluate a ground question or a variable projection.

    Parameters
    ----------
    text : str
        Ontology source.
    path : Path, optional
        Location for resolving imports.
    method : str
        Ask or select operation.
    arg : str
        Expression submitted to the REPL binder.

    Returns
    -------
    AskResult or SelectResult
        Verdict and explanation or projected bindings.
    """
    program, request = Repl.request(
        text,
        'prove' if method == 'ask' else 'select',
        arg,
        path,
    )
    name, facts, rules, _ = program
    if method == 'ask':
        status, explanation = answer(program, request)
        return {'ontology': name, 'status': status, 'explanation': explanation}
    cols, body = cast(tuple[tuple[str, ...], tuple[Atom, ...]], request[1])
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


# !SECTION


# SECTION: FUNCTIONS


def execute(
    request: Request,
    text: str,
    path: Path | None = None,
) -> Result:
    """
    Evaluate one request against a supplied ontology.

    Parameters
    ----------
    request : Request
        Operation, expression and engine constraints.
    text : str
        Ontology contents.
    path : Path, optional
        Origin used for imports and diagnostic locations.

    Returns
    -------
    Result
        Native status and supporting evidence.

    Raises
    ------
    SDKError
        If routing, validation or evaluation fails.
    """
    engines = request.route()
    op, s = request.operation, request.expression.strip()
    proof = op == 'prove'
    try:
        if engines == ['logic']:
            logical = _logic(text, path, 'ask' if proof else 'select', s)
            head = (logical['ontology'], op, s, engines)
            if proof:
                answer_data = cast(AskResult, logical)
                return Result(
                    *head,
                    answer_data['status'],
                    'logical entailment',
                    [dict(explanation=answer_data['explanation'])],
                )
            projection = cast(SelectResult, logical)
            return Result(
                *head,
                'ANSWERED',
                'logical projection',
                [dict(matches=len(projection['rows']))],
                columns=projection['columns'],
                rows=projection['rows'],
            )
        name, facts, _, _ = checked(text, path)
        head = (name, op, s, engines)
        schema = getattr(facts, 'schema', {})
        scope = schema.get('namespace', name)
        if engines == ['modal']:
            frame = schema.get('modal', {}).get(scope)
            if not frame:
                raise SDKError('MISSING_CONTEXT', 'a modal frame is required')
            modal_data = modal.query(frame, request.world or frame['actual'], s)
            return Result(
                *head,
                str(modal_data.pop('status')),
                'modal entailment',
                [modal_data],
            )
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
                        dict(weights={}, variables={}, bayesian={}),
                        None,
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
            'MODEL_ERROR',
            d.message,
            line=d.line,
            column=d.column,
            path=d.path,
        ) from exc


def render(
    result: InferResult,
) -> str:
    """
    Format the result for the CLI or REPL.

    Parameters
    ----------
    result : InferResult
        Exported inference including its evidence.

    Returns
    -------
    str
        Status, answer, method and trace in display order.
    """
    label = result['status'] + ' [' + ', '.join(result['engines']) + ']'
    lines = [label + ' ' + result['expression']]
    if 'value' in result:
        lines[0] += ' = ' + result['value']
    if 'columns' in result:
        lines.extend(' | '.join(row) for row in [result['columns'], *result['rows']])
    lines.append('Method: ' + result['method'])
    for step in result['evidence']:
        lines.append(
            str(step.get('explanation') or json.dumps(step, ensure_ascii=False)),
        )
    return '\n'.join(lines)


def command(
    argv: list[str],
    session: Repl | None = None,
) -> int:
    """
    Run inference on a file or the active session.

    Parameters
    ----------
    argv : list of str
        Arguments after the infer command.
    session : Repl, optional
        Use the in-memory ontology instead of a file.

    Returns
    -------
    int
        Zero for success, one for an unproved claim, two for errors.
    """
    from .v1 import infer

    class Parser(argparse.ArgumentParser):
        """Preserve JSON error framing for invalid CLI arguments."""

        def error(
            self: 'Parser',
            message: str,
        ) -> NoReturn:
            """
            Report an argument error and stop parsing.

            Parameters
            ----------
            message : str
                Explanation supplied by the parser.

            Raises
            ------
            SystemExit
                Stop with the command usage error status.
            """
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
            '--engine',
            default='auto',
            help='auto or ' + ', '.join(ENGINES),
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
        return exc.code if isinstance(exc.code, int) else 2
    try:
        request = Request(
            args.operation,
            ' '.join(args.expression),
            args.engine,
            args.world,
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


# !SECTION
