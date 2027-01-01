"""
:mod:`modellang_core.cli.category` module.

Handle category arguments, terminal output, and exit status.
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
    Run the category command.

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
        prog='model category',
        description='Check finite categories and inspect composition.',
    )
    operations = file_operations(
        parser,
        report='show exhaustive law checks',
        table='list all defined composites',
        compose='apply the first morphism then the second',
    )
    operations['table'].add_argument('terms', action='append', metavar='name')
    compose = operations['compose']
    compose.add_argument('terms', action='append', metavar='first')
    compose.add_argument('terms', action='append', choices=['then'], metavar='then')
    compose.add_argument('terms', action='append', metavar='second')
    return run_report(
        parser,
        argv,
        lambda args: evaluate(
            'category',
            [args.op, *args.terms],
            checked_file(args.file),
        ),
    )


# !SECTION
