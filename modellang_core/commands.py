"""
:mod:`modellang_core.commands` module.

Handle argument parsing and terminal output for domain reports.
"""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Literal

# SECTION: FUNCTIONS


def file_operations(
    parser: argparse.ArgumentParser,
    **descriptions: str,
) -> dict[str, argparse.ArgumentParser]:
    """
    Register report operations that take an ontology path first.

    Parameters
    ----------
    parser : argparse.ArgumentParser
        Parent command parser.
    **descriptions : str
        Help text keyed by operation in display order.

    Returns
    -------
    dict
        Child parsers ready for operation-specific arguments.
    """
    commands = parser.add_subparsers(dest='op', required=True)
    operations = {}
    for name, description in descriptions.items():
        child = commands.add_parser(name, help=description, description=description)
        child.add_argument('file', type=Path)
        # Collect positional operands in the same order as the evaluator.
        child.set_defaults(terms=[])
        operations[name] = child
    return operations


def parse_arguments(
    parser: argparse.ArgumentParser,
    argv: list[str],
) -> argparse.Namespace | int:
    """
    Parse arguments without terminating the calling process.

    Parameters
    ----------
    parser : argparse.ArgumentParser
        Parser responsible for usage and error formatting.
    argv : list of str
        Arguments following the command name.

    Returns
    -------
    argparse.Namespace or int
        Parsed arguments, or the exit status for help or invalid input.
    """
    try:
        return parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2


def run_report(
    parser: argparse.ArgumentParser,
    argv: list[str],
    render: Callable[[argparse.Namespace], str],
    *,
    error_status: Literal[1, 2] = 2,
) -> int:
    """
    Print a report or a diagnostic without exiting the calling process.

    Parameters
    ----------
    parser : argparse.ArgumentParser
        Command parser whose program name prefixes runtime errors.
    argv : list of str
        Arguments following the command name.
    render : callable
        Produce the report from the parsed arguments.
    error_status : int, optional
        Status for evaluation errors. Usage errors always return two.

    Returns
    -------
    int
        Zero for success or help, otherwise the usage or evaluation status.
    """
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        print(render(args))
    except (ValueError, OSError, RecursionError) as exc:
        print(f'{parser.prog}: {exc}', file=sys.stderr)
        return error_status
    return 0


# !SECTION
