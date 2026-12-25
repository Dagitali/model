"""
:mod:`modellang_core.commands` module.

Handle argument parsing and terminal output for domain reports.
"""

import argparse
import sys
from collections.abc import Callable

# SECTION: FUNCTIONS


def run_report(
    parser: argparse.ArgumentParser,
    argv: list[str],
    render: Callable[[argparse.Namespace], str],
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

    Returns
    -------
    int
        Zero for help or success, two for invalid input.
    """
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        print(render(args))
    except (ValueError, OSError, RecursionError) as exc:
        print(f'{parser.prog}: {exc}', file=sys.stderr)
        return 2
    return 0


# !SECTION
