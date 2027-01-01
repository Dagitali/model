"""
:mod:`modellang_core.cli.truth_tables` module.

Handle truth tables arguments, terminal output, and exit status.
"""

import argparse
import json
import sys
from pathlib import Path

from ..language.records import Facts
from ..language.validation import checked, checked_file
from ..logic.truth_tables import (
    DEFAULT_MAX_ROWS,
    DEFAULT_MAX_TERMS,
    analyze,
    truth_table,
)
from .reporting import run_report

# SECTION: PROTECTED FUNCTIONS


def _render(
    args: argparse.Namespace,
) -> str:
    """
    Render a table or analysis in text or JSON.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed file, expression, output format, and row budget.

    Returns
    -------
    str
        Complete report ready for terminal output.

    Raises
    ------
    ValueError
        If the input lacks a typed formula vocabulary.
    """
    _, facts, _, _ = (
        checked(sys.stdin.read(), None)
        if args.file == Path('-')
        else checked_file(args.file)
    )
    if not isinstance(facts, Facts) or not hasattr(facts, 'module'):
        raise ValueError('truth tables require a typed ontology with version: 1')
    if args.max_terms is not None and not (args.cnf or args.dnf):
        raise ValueError('--max-terms requires --cnf or --dnf')
    if args.analyze or args.equivalent_to is not None or args.cnf or args.dnf:
        result = analyze(
            facts,
            args.expression,
            equivalent_to=args.equivalent_to,
            cnf=args.cnf,
            dnf=args.dnf,
            max_rows=args.max_rows,
            max_terms=DEFAULT_MAX_TERMS if args.max_terms is None else args.max_terms,
        )
        if args.json:
            return json.dumps(result, ensure_ascii=False)
        return '\n'.join(
            f'{key.upper() if key in ('cnf', 'dnf') else key.title()}: '
            + (value if isinstance(value, str) else json.dumps(value))
            for key, value in result.items()
        )
    table = truth_table(facts, args.expression, max_rows=args.max_rows)
    if args.json:
        return json.dumps(table, ensure_ascii=False)
    header = '\t'.join([*table['variables'], args.expression])
    rows = ('\t'.join(str(value).lower() for value in row) for row in table['rows'])
    return '\n'.join([header, *rows, f'Classification: {table['classification']}'])


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the truth-table command.

    Parameters
    ----------
    argv : list of str
        Arguments following the command name.

    Returns
    -------
    int
        Zero for a complete report or help, two for invalid requests.
    """
    parser = argparse.ArgumentParser(
        prog='model truth-table',
        description='Classify a formula over all assignments, ignoring premise values.',
    )
    parser.add_argument('file', type=Path, help='ontology declaring the propositions')
    parser.add_argument('expression', help='quoted propositional formula')
    parser.add_argument(
        '--max-rows',
        type=int,
        default=DEFAULT_MAX_ROWS,
        help='maximum number of assignments (default: %(default)s)',
    )
    parser.add_argument(
        '--analyze',
        action='store_true',
        help='report validity and satisfiability',
    )
    parser.add_argument('--equivalent-to', metavar='FORMULA', help='compare formulas')
    parser.add_argument(
        '--cnf',
        action='store_true',
        help='emit conjunctive normal form',
    )
    parser.add_argument(
        '--dnf',
        action='store_true',
        help='emit disjunctive normal form',
    )
    parser.add_argument(
        '--max-terms',
        type=int,
        help=f'maximum clauses or terms per form (default: {DEFAULT_MAX_TERMS})',
    )
    parser.add_argument('--json', action='store_true', help='emit the report as JSON')
    return run_report(parser, argv, _render)


# !SECTION
