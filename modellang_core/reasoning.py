"""
:mod:`modellang_core.reasoning` module.

Execute routed inference requests for the CLI, REPL, and SDK v1.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import NoReturn, Protocol, Self

from . import evidence
from .client_requests import resolve_input, sdk_errors
from .commands import parse_arguments
from .contracts import AskResult, SelectResult
from .contracts import InferResult as InferResult
from .contracts import Operation as Operation
from .contracts import SDKError as SDKError
from .conversation import answer
from .evidence import Result as Result
from .evidence import render as render
from .execution import bind, project
from .language.records import Facts
from .language.validation import checked, prepare
from .lexical import ID as ID
from .logic import fuzzy, modal
from .logic.formulas import Parser
from .math import probability
from .numeric_syntax import MEASURES as MEASURES
from .routing import ENGINES as ENGINES
from .routing import OPERATIONS as OPERATIONS
from .routing import Request as Request

# SECTION: PROTOCOLS


class _Session(Protocol):
    """Start a new inference request against the in-memory ontology."""

    source: str
    path: Path | None

    def clear_answer(self: Self) -> None:
        """Discard the previous explanation and pending learning proposals."""
        ...


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _logic(
    text: str,
    path: Path | None,
    method: str,
    arg: str,
) -> AskResult | SelectResult:
    """
    Evaluate a ground question, logical formula, or projection.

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

    Raises
    ------
    ValueError
        If the question cannot be resolved against the ontology.
    """
    try:
        prepared, request = bind(
            text,
            'prove' if method == 'ask' else 'select',
            arg,
            path,
        )
    except ValueError:
        # Keep native ground questions on their existing evidence path.
        if method != 'ask':
            raise
        prepared = prepare(text, path)
        name, facts, _, _ = prepared.program
        prover = prepared.prover
        if not prover or not isinstance(facts, Facts):
            raise
        if not (
            'propositions' in facts.schema or 'predicate_types' in facts.schema
        ) and not re.search(
            r'[∀∃(=≠]|\b(?:true|false|forall|exists)\b',
            arg,
        ):
            raise
        parser = Parser(arg, facts.module, facts.signatures)
        tree = parser.parse()
        status, detail = prover.verdict(prover.formula(tree, {}))
        return {
            'ontology': name,
            'status': 'DISPROVED' if status == 'REFUTED' else status,
            'explanation': detail,
        }
    program = prepared.program
    name = program[0]
    if request[0] != 'select':
        status, explanation = answer(program, request)
        return {'ontology': name, 'status': status, 'explanation': explanation}
    cols, body = request[1]
    rows = project(cols, body, prepared.index, prepared.prover)
    return {
        'ontology': name,
        'columns': list(cols),
        'rows': [list(row) for row in rows],
    }


def _read_stdin() -> str:
    """
    Read the ontology supplied to the inference command.

    Returns
    -------
    str
        Source text without a filesystem base for imports.

    Raises
    ------
    SDKError
        If standard input cannot be read or decoded.
    """
    try:
        return sys.stdin.read()
    except (OSError, ValueError) as exc:
        raise SDKError('FILE_ERROR', str(exc)) from exc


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
        Operation, expression, and engine constraints.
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
        If routing, validation, or evaluation fails.
    """
    engines = request.route()
    op, s = request.operation, request.expression.strip()
    proof = op == 'prove'
    with sdk_errors(text, path):
        if engines == ['logic']:
            logical = _logic(text, path, 'ask' if proof else 'select', s)
            return evidence.logical((logical['ontology'], op, s, engines), logical)
        name, facts, _, _ = checked(text, path)
        head = (name, op, s, engines)
        schema = getattr(facts, 'schema', {})
        scope = schema.get('namespace', name)
        if engines == ['modal']:
            frame = schema.get('modal', {}).get(scope)
            if not frame:
                raise SDKError('MISSING_CONTEXT', 'a modal frame is required')
            modal_data = modal.query(frame, request.world or frame['actual'], s)
            return evidence.modal(head, modal_data)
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
        return evidence.numeric(head, raw)


def command(
    argv: list[str],
    session: _Session | None = None,
) -> int:
    """
    Run inference on a file, standard input, or the active session.

    Parameters
    ----------
    argv : list of str
        Arguments after the infer command.
    session : _Session, optional
        Use the in-memory ontology instead of a file.

    Returns
    -------
    int
        Zero for success, one for an unproved claim, two for errors.
    """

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
            sub.add_argument('file', help='ontology path or - for standard input')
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
    args = parse_arguments(parser, argv)
    if session is not None and args != 0:
        # Only help exits successfully without starting a new question.
        session.clear_answer()
    if isinstance(args, int):
        return args
    try:
        request = Request(
            args.operation,
            ' '.join(args.expression),
            args.engine,
            args.world,
        )
        if session:
            text, path = session.source, session.path
        elif args.file == '-':
            text, path = _read_stdin(), None
        else:
            text, path = resolve_input(None, args.file)
        result = execute(request, text, path).export()
    except SDKError as exc:
        print(
            json.dumps({'error': exc.as_dict()}) if args.json else f'{exc.code}: {exc}',
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, ensure_ascii=False) if args.json else render(result))
    return int(args.operation == 'prove' and result['status'] != 'PROVED')


# !SECTION
