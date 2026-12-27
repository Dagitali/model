"""
:mod:`modellang_core.logic.truth_tables` module.

Enumerate Boolean assignments independently of the ontology's premises.
"""

import argparse
import json
import operator
import sys
from collections.abc import Callable
from itertools import product
from pathlib import Path
from typing import TypedDict

from ..commands import run_report
from ..formulas import Parser
from ..syntax import Facts
from ..validation import checked, checked_file

# SECTION: CONSTANTS

DEFAULT_MAX_ROWS = 1024
BINARY: dict[str, Callable[[bool, bool], bool]] = {
    '∧': operator.and_,
    '∨': operator.or_,
    '⊕': operator.xor,
    '⇒': lambda left, right: not left or right,
    '⇔': operator.eq,
}

# !SECTION

# SECTION: TYPES

type Predicate = Callable[[dict[str, bool]], bool]


class TruthTable(TypedDict):
    """
    Represent the complete table for a single formula.

    Attributes
    ----------
    variables : list of str
        Proposition columns in ascending name order.
    rows : list of tuples
        Assignments followed by the corresponding formula value.
    classification : str
        Tautology, contradiction, or contingency.
    """

    variables: list[str]
    rows: list[tuple[bool, ...]]
    classification: str


# !SECTION

# SECTION: FUNCTIONS


def _compile(
    tree: object,
    names: set[str],
) -> Predicate:
    """
    Validate a resolved formula and collect variables before enumeration.

    Parameters
    ----------
    tree : object
        Resolved expression from the formula parser.
    names : set of str
        Qualified names encountered in the expression.

    Returns
    -------
    callable
        Boolean evaluator for a complete assignment.

    Raises
    ------
    ValueError
        If the formula contains a non-propositional operand.
    """
    match tree:
        case ('bool', bool(value)):
            return lambda _: value
        case ('proposition', str(name)):
            names.add(name)
            return operator.itemgetter(name)
        case ('¬', child):
            operand = _compile(child, names)
            return lambda values: not operand(values)
        case (str(op), left, right) if op in BINARY:
            combine = BINARY[op]
            lhs = _compile(left, names)
            rhs = _compile(right, names)
            return lambda values: combine(lhs(values), rhs(values))
        case _:
            raise ValueError('truth tables require a propositional formula')


def truth_table(
    facts: Facts,
    expression: str,
    *,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> TruthTable:
    """
    Classify a formula over every assignment to its distinct propositions.

    Parameters
    ----------
    facts : Facts
        Checked ontology with its linked declarations.
    expression : str
        Formula in the entry module's vocabulary.
    max_rows : int, optional
        Maximum number of assignments to enumerate.

    Returns
    -------
    TruthTable
        Complete rows in false-first lexicographic order.

    Raises
    ------
    ValueError
        If the formula is invalid or the table exceeds the row budget.
    """
    if max_rows < 1:
        raise ValueError('--max-rows must be a positive integer')
    module = facts.module
    tree = Parser(expression, module, facts.signatures).parse()
    names: set[str] = set()
    evaluate = _compile(tree, names)
    count = len(names)
    size = 1 << count
    if size > max_rows:
        required = str(size) if count < 64 else f'2^{count}'
        noun = 'proposition' if count == 1 else 'propositions'
        raise ValueError(
            f'{count} {noun}: {required} rows required, exceeding the limit '
            f'of {max_rows}. Reduce the formula or increase --max-rows.',
        )

    prefixes = {dep.namespace: alias + '.' for alias, dep in module.imports.items()}
    prefixes[module.namespace] = ''
    columns = {}
    for name in names:
        namespace, key = name.split('.', 1)
        columns[prefixes[namespace] + key] = name
    variables = sorted(columns)
    keys = [columns[key] for key in variables]
    rows = [
        (*values, evaluate(dict(zip(keys, values, strict=True))))
        for values in product((False, True), repeat=count)
    ]
    outcomes = {row[-1] for row in rows}
    classification = (
        'contingency'
        if len(outcomes) == 2
        else 'tautology'
        if True in outcomes
        else 'contradiction'
    )
    return TruthTable(variables=variables, rows=rows, classification=classification)


def _render(
    args: argparse.Namespace,
) -> str:
    """
    Render a validated table as JSON or a tab-separated report.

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
    table = truth_table(facts, args.expression, max_rows=args.max_rows)
    if args.json:
        return json.dumps(table, ensure_ascii=False)
    header = '\t'.join([*table['variables'], args.expression])
    rows = ('\t'.join(str(value).lower() for value in row) for row in table['rows'])
    return '\n'.join([header, *rows, f'Classification: {table['classification']}'])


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
        Zero for a complete table or help, two for invalid requests.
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
    parser.add_argument('--json', action='store_true', help='emit Boolean rows as JSON')
    return run_report(parser, argv, _render)


# !SECTION
