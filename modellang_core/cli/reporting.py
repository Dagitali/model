"""
:mod:`modellang_core.cli.reporting` module.

Render domain reports and route diagnostics to standard error.
"""

import argparse
import sys
from collections.abc import Callable
from typing import Literal

from .arguments import parse_arguments

# SECTION: FUNCTIONS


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
