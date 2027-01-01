"""
:mod:`modellang_core.cli.biology` module.

Handle biology arguments, terminal output, and exit status.
"""

import argparse
from pathlib import Path

from ..science.biology import describe
from .reporting import run_report

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the biology command.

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
        prog='model biology',
        description='Explore classification and anatomy in a MODEL file.',
    )
    sub = parser.add_subparsers(dest='operation', required=True)
    for op, desc in (
        ('lineage', 'show higher taxa'),
        ('parts', 'list contained parts'),
        ('containers', 'list containing structures and organisms'),
    ):
        child = sub.add_parser(op, help=desc)
        child.add_argument('file', type=Path)
        child.add_argument('name')
    return run_report(
        parser,
        argv,
        lambda args: describe(checked_file(args.file), args.operation, args.name),
    )


# !SECTION
