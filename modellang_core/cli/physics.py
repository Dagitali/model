"""
:mod:`modellang_core.cli.physics` module.

Handle physics arguments, terminal output, and exit status.
"""

import argparse

from ..science.physics import evaluate
from .reporting import run_report

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the physics command.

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
        prog='model physics',
        description='Check dimensions and scalar/vector consistency.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    p = commands.add_parser(
        'check',
        help='check a quoted equation',
        description="Example: model physics check 'F = m*a'",
    )
    p.add_argument('equation')
    commands.add_parser('symbols', help='list mechanics quantities')
    commands.add_parser('laws', help='show equations and their physical assumptions')
    return run_report(
        parser,
        argv,
        lambda args: evaluate(args.operation, getattr(args, 'equation', '')),
        error_status=1,
    )


# !SECTION
