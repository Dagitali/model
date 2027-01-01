"""
:mod:`modellang_core.cli.fuzzy` module.

Handle fuzzy arguments, terminal output, and exit status.
"""

import argparse
import re

from ..interactive.registry import evaluate
from ..numeric_syntax import NUMBER
from .arguments import file_operations
from .reporting import run_report

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the fuzzy command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from ..language.validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model fuzzy',
        description='Inspect graded membership and inclusive alpha cuts.',
    )
    operations = file_operations(
        parser,
        report='show sets and calculated degrees',
        degree='evaluate a set expression',
        cut='find members with degree at least the level',
    )
    operations['degree'].add_argument(
        'terms',
        action='extend',
        nargs='+',
        metavar='expression',
    )
    operations['cut'].add_argument('terms', action='append', metavar='set')
    for name in ('degree', 'cut'):
        operations[name].add_argument(
            'terms',
            action='append',
            choices=['at'],
            metavar='at',
        )
        operations[name].add_argument('terms', action='append', metavar='value')
    # A signed fraction such as -1/2 looks like an option to argparse.
    if (
        argv
        and re.fullmatch(NUMBER, argv[-1])
        and argv[-1].startswith('-')
        and '--' not in argv
    ):
        argv = [*argv[:-1], '--', argv[-1]]
    return run_report(
        parser,
        argv,
        lambda args: evaluate('fuzzy', [args.op, *args.terms], checked_file(args.file)),
    )


# !SECTION
