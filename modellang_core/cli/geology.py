"""
:mod:`modellang_core.cli.geology` module.

Handle geology arguments, terminal output, and exit status.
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
    Run the geology command.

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
        prog='model geology',
        description='Compare geological ages and inspect field observations.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in dict(
        time='AGE, e.g. 150 ± 2 Ma',
        compare='AGE with AGE',
        date='FRACTION remaining with half-life AGE',
        scale='list older boundaries in Ma',
        report='FILE',
    ).items():
        child = sub.add_parser(op, help=desc, description=desc)
        if op != 'scale':
            child.add_argument('values', nargs=1 if op == 'report' else '+')
    return run_report(
        parser,
        argv,
        lambda args: (
            evaluate('geology', ['report'], checked_file(Path(args.values[0])))
            if args.op == 'report'
            else evaluate('geology', [args.op, *getattr(args, 'values', [])])
        ),
    )


# !SECTION
