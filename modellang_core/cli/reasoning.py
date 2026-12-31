"""
:mod:`modellang_core.cli.reasoning` module.

Handle inference requests from the terminal and interactive shell.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import NoReturn, Protocol, Self

from ..client_requests import resolve_input
from ..commands import parse_arguments
from ..contracts import SDKError
from ..reasoning.evidence import render
from ..reasoning.execution import execute
from ..reasoning.routing import ENGINES, OPERATIONS, Request

# SECTION: PROTECTED PROTOCOLS


class _Session(Protocol):
    """Start a new inference request against the in-memory ontology."""

    source: str
    path: Path | None

    def clear_answer(self: Self) -> None:
        """Discard the previous explanation and pending learning proposals."""
        ...


# !SECTION


# SECTION: PROTECTED FUNCTIONS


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
