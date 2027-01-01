"""
:mod:`modellang_core.cli.information` module.

Handle information arguments, terminal output, and exit status.
"""

import argparse
from pathlib import Path

from ..interactive.registry import evaluate
from .reporting import run_report

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the information command.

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
        prog='model information',
        description='Compute Shannon information in bits.',
    )
    subs = parser.add_subparsers(dest='op', required=True)
    for op, usage in [
        ('report', ''),
        ('entropy', 'X'),
        ('joint-entropy', 'X and Y'),
        ('conditional-entropy', 'X given Y'),
        ('mutual-information', 'X and Y'),
        ('information-gain', 'X from Y'),
    ]:
        sub = subs.add_parser(
            op,
            help=('FILE ' + usage).strip(),
            usage=f'%(prog)s FILE {usage}'.strip(),
        )
        sub.add_argument('file', type=Path)
        if usage:
            sub.add_argument('terms', nargs='+')
    return run_report(
        parser,
        argv,
        lambda args: evaluate(
            'information',
            [args.op, *getattr(args, 'terms', [])],
            checked_file(args.file),
        ),
    )


# !SECTION
