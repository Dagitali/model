"""
:mod:`modellang_core.interactive.inference` module.

Share inference syntax and evidence output across terminal clients.
"""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn, Protocol, Self

from ..reasoning.evidence import render
from ..reasoning.execution import execute
from ..reasoning.routing import ENGINES, OPERATIONS, Request
from ..reasoning.validation import SDKError

# SECTION: PROTECTED PROTOCOLS


class _Session(Protocol):
    """Start a new inference request against the in-memory ontology."""

    source: str
    path: Path | None

    def clear_answer(self: Self) -> None:
        """Discard the previous explanation and pending learning proposals."""
        ...


# !SECTION


# SECTION: PROTECTED CLASSES


class _JsonParser(argparse.ArgumentParser):
    """Preserve JSON error framing for invalid CLI arguments."""

    def error(
        self: Self,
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
        self.exit(
            2,
            json.dumps({'error': SDKError('INVALID_PARAMS', message).as_dict()}) + '\n',
        )


# !SECTION


# SECTION: FUNCTIONS


def infer(
    argv: list[str],
    session: _Session,
) -> None:
    """
    Evaluate an interactive question while keeping help requests read-only.

    Parameters
    ----------
    argv : list of str
        Operands following the shell command.
    session : _Session
        Live program and answer history.
    """
    parser = inference_parser(argv, interactive=True)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if exc.code != 0:
            session.clear_answer()
        return
    session.clear_answer()
    report(args, lambda: (session.source, session.path))


def inference_parser(
    argv: list[str],
    *,
    interactive: bool,
) -> argparse.ArgumentParser:
    """
    Build an inference parser with the requested diagnostic format.

    Parameters
    ----------
    argv : list of str
        Original operands including any JSON flag.
    interactive : bool
        Omit the file operand when a live session provides the source.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the selected client.
    """
    parser_type = _JsonParser if '--json' in argv else argparse.ArgumentParser
    parser = parser_type(
        prog=':infer' if interactive else 'model infer',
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
        if not interactive:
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
    return parser


def report(
    args: argparse.Namespace,
    read: Callable[[], tuple[str, Path | None]],
) -> int:
    """
    Execute a parsed inference request and print evidence or diagnostics.

    Parameters
    ----------
    args : argparse.Namespace
        Validated operation, expression, engine, and output options.
    read : Callable
        Supply the ontology text and optional source path.

    Returns
    -------
    int
        Zero for success, one for an unproved claim, or two for errors.
    """
    try:
        request = Request(
            args.operation,
            ' '.join(args.expression),
            args.engine,
            args.world,
        )
        text, path = read()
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
