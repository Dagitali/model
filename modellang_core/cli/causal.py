"""
:mod:`modellang_core.cli.causal` module.

Handle causal arguments, terminal output, and exit status.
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
    Run the causal command.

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
        prog='model causal',
        description='Inspect finite causal graphs and compute exact effects.',
    )
    operations = file_operations(
        parser,
        report='list graph edges and evaluations',
        query=(
            'OUTCOME [given CONDITION, ...]. Use NAME, not NAME, do(NAME), '
            'or do(not NAME). Assign each variable at most once.'
        ),
        adjusted='OUTCOME given [not] TREATMENT',
        effect='TREATMENT on OUTCOME',
    )
    for name in ('query', 'adjusted', 'effect'):
        operations[name].add_argument('terms', action='append', metavar='graph')
        operations[name].add_argument(
            'terms',
            action='extend',
            nargs='+',
            metavar='expression',
        )
    return run_report(
        parser,
        argv,
        lambda args: evaluate(
            'causal',
            [args.op, *args.terms],
            checked_file(args.file),
        ),
    )


# !SECTION
