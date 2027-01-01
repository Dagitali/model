"""
:mod:`modellang_core.cli.chemistry` module.

Handle chemistry arguments, terminal output, and exit status.
"""

import argparse

from ..science.chemistry import USAGE, evaluate
from .reporting import run_report

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the chemistry command.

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
        prog='model chemistry',
        description='Count atoms, check conservation and calculate molar quantities.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    for name, usage in USAGE.items():
        sub = commands.add_parser(name, help=usage, usage='%(prog)s [-h] ' + usage)
        sub.add_argument('terms', nargs='+', metavar='ARG', help=usage)
    return run_report(
        parser,
        argv,
        lambda args: evaluate(args.operation, ' '.join(args.terms)),
        error_status=1,
    )


# !SECTION
