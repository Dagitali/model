"""
:mod:`modellang_core.cli.meteorology` module.

Handle meteorology arguments, terminal output, and exit status.
"""

import argparse

from ..interactive.registry import evaluate
from .arguments import file_operations
from .reporting import run_report

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the meteorology command.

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
        prog='model meteorology',
        description='Inspect weather records and reconcile observations.',
    )
    operations = file_operations(
        parser,
        report='show original and normalized readings',
        compare='compare two readings in a file',
    )
    compare = operations['compare']
    compare.add_argument('terms', action='append', metavar='first')
    compare.add_argument('terms', action='append', choices=['with'], metavar='with')
    compare.add_argument('terms', action='append', metavar='second')
    return run_report(
        parser,
        argv,
        lambda args: evaluate(
            'meteorology',
            [args.op, *args.terms],
            checked_file(args.file),
        ),
    )


# !SECTION
