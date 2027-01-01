"""
:mod:`modellang_core.cli.astronomy` module.

Handle astronomy arguments, terminal output, and exit status.
"""

import argparse
from pathlib import Path

from ..interactive.registry import evaluate
from .reporting import run_report

# SECTION: PROTECTED FUNCTIONS


def _render_command(
    args: argparse.Namespace,
) -> str:
    """
    Inspect a saved system or calculate a distance or light time.

    Parameters
    ----------
    args : argparse.Namespace
        Orbit, report, or conversion operands.

    Returns
    -------
    str
        Formatted astronomy result.
    """
    from ..language.validation import checked_file

    program = None
    request = [args.op]
    if args.op in ('orbit', 'report'):
        program = checked_file(args.file)
        if args.op == 'orbit':
            request.append(args.body)
    else:
        request.extend([args.value, args.unit])
        if args.op == 'convert':
            request.extend(['to', args.target])
    return evaluate('astronomy', request, program)


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the astronomy command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model astronomy',
        description='Inspect orbits and convert astronomical distances.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in (
        ('report', 'show bodies and normalized measurements'),
        ('orbit', "trace a body's recorded primaries"),
        ('light-time', 'compute one-way travel time in vacuum'),
        ('convert', 'convert distances'),
    ):
        p = sub.add_parser(op, help=desc, description=desc)
        if op in ('orbit', 'report'):
            p.add_argument('file', type=Path)
            if op == 'orbit':
                p.add_argument('body')
        else:
            p.add_argument('value')
            p.add_argument('unit')
            if op == 'convert':
                p.add_argument('link', choices=['to'], metavar='to')
                p.add_argument('target')
    return run_report(parser, argv, _render_command)


# !SECTION
