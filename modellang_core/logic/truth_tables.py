"""
:mod:`modellang_core.logic.truth_tables` module.

Enumerate Boolean assignments independently of the ontology's premises.
"""

import argparse
import json
import operator
import sys
from collections.abc import Callable, Iterator
from itertools import product
from pathlib import Path
from typing import NotRequired, TypedDict

from ..commands import run_report
from ..language.records import Facts
from ..language.validation import checked, checked_file
from .formulas import Parser

# SECTION: CONSTANTS

DEFAULT_MAX_ROWS = 1024
DEFAULT_MAX_TERMS = 256
BINARY: dict[str, Callable[[bool, bool], bool]] = {
    '∧': operator.and_,
    '∨': operator.or_,
    '⊕': operator.xor,
    '⇒': lambda left, right: not left or right,
    '⇔': operator.eq,
}


# !SECTION


# SECTION: TYPE ALIASES


type Predicate = Callable[[dict[str, bool]], bool]


# !SECTION


# SECTION: TYPED DICTIONARIES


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


class Analysis(TypedDict):
    """Report semantic properties and any requested comparisons or forms."""

    valid: bool
    satisfiable: bool
    equivalent: NotRequired[bool]
    counterexample: NotRequired[dict[str, bool]]
    cnf: NotRequired[str]
    dnf: NotRequired[str]


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _classify(
    variables: list[str],
    rows: list[tuple[bool, ...]],
) -> TruthTable:
    """
    Classify the output column of a complete table.

    Parameters
    ----------
    variables : list of str
        Input column labels.
    rows : list of tuple
        All assignments followed by their results.

    Returns
    -------
    TruthTable
        Rows and their classification.
    """
    outcomes = {row[-1] for row in rows}
    classification = (
        'contingency'
        if len(outcomes) == 2
        else 'tautology'
        if True in outcomes
        else 'contradiction'
    )
    return TruthTable(variables=variables, rows=rows, classification=classification)


def _normal_form(
    table: TruthTable,
    *,
    dnf: bool,
    max_terms: int,
) -> str:
    """
    Build a minterm for each true row or a clause excluding each false row.

    Parameters
    ----------
    table : TruthTable
        Complete assignment space for the input formula.
    dnf : bool
        Select disjunction of minterms instead of conjunction of clauses.
    max_terms : int
        Maximum number of terms or clauses in the result.

    Returns
    -------
    str
        Reusable MODEL expression in deterministic row order.

    Raises
    ------
    ValueError
        If the expansion exceeds the configured output limit.
    """
    if table['classification'] != 'contingency':
        return 'true' if table['classification'] == 'tautology' else 'false'
    count = sum(row[-1] == dnf for row in table['rows'])
    if count > max_terms:
        kind = 'DNF terms' if dnf else 'CNF clauses'
        raise ValueError(
            f'{count} {kind} required, exceeding the limit of {max_terms}. '
            'Reduce the formula or increase --max-terms.',
        )
    inner, outer = (' ∧ ', ' ∨ ') if dnf else (' ∨ ', ' ∧ ')
    terms = []
    for row in table['rows']:
        if row[-1] != dnf:
            continue
        term = inner.join(
            name if value == dnf else '¬' + name
            for name, value in zip(table['variables'], row[:-1], strict=True)
        )
        terms.append(f'({term})' if count > 1 and len(row) > 2 else term)
    return outer.join(terms)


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


def _rows(
    tree: object,
    max_rows: int,
    *parsers: Parser,
) -> tuple[list[str], Iterator[tuple[bool, ...]]]:
    """
    Enumerate a parsed formula or a comparison of two parsed formulas.

    Parameters
    ----------
    tree : object
        Resolved formula tree.
    max_rows : int
        Maximum number of assignments.
    *parsers : Parser
        Parsed inputs retaining the spellings of their propositions.

    Returns
    -------
    tuple
        Variable names and a lazy iterator over the rows.

    Raises
    ------
    ValueError
        If the row budget is invalid or insufficient.
    """
    names: set[str] = set()
    evaluate = compile_predicate(tree, names)
    values_by_row = assignments(len(names), max_rows)

    # A shared proposition has one truth value even under several aliases.
    columns = {}
    for name in names:
        label = min(
            parser.proposition_names[name]
            for parser in parsers
            if name in parser.proposition_names
        )
        columns[label] = name
    variables = sorted(columns)
    keys = [columns[key] for key in variables]
    rows = (
        (*values, evaluate(dict(zip(keys, values, strict=True))))
        for values in values_by_row
    )
    return variables, rows


# !SECTION


# SECTION: FUNCTIONS


def analyze(
    facts: Facts,
    expression: str,
    *,
    equivalent_to: str | None = None,
    cnf: bool = False,
    dnf: bool = False,
    max_rows: int = DEFAULT_MAX_ROWS,
    max_terms: int = DEFAULT_MAX_TERMS,
) -> Analysis:
    """
    Check a proposition independently of the ontology's premise values.

    Parameters
    ----------
    facts : Facts
        Validated declarations for both formulas.
    expression : str
        Formula to check and optionally convert.
    equivalent_to : str, optional
        Compare on the union of both formulas' variables.
    cnf : bool, optional
        Include conjunctive normal form.
    dnf : bool, optional
        Include disjunctive normal form.
    max_rows : int, optional
        Assignment limit for the combined vocabulary.
    max_terms : int, optional
        Separate output limit for each requested form.

    Returns
    -------
    Analysis
        Validity, satisfiability, requested forms, and optional equivalence
        with the first distinguishing assignment on disagreement.

    Raises
    ------
    ValueError
        If a formula is invalid or a budget is invalid or exceeded.
    """
    if not isinstance(max_terms, int) or isinstance(max_terms, bool) or max_terms < 1:
        raise ValueError('--max-terms must be a positive integer')
    parser = Parser(expression, facts.module, facts.signatures)
    tree = parser.parse()
    witness = None
    if equivalent_to is not None:
        other = Parser(equivalent_to, facts.module, facts.signatures)
        comparison = ('⇔', tree, other.parse())
        names, comparisons = _rows(comparison, max_rows, parser, other)
        witness = next(
            (
                dict(zip(names, row[:-1], strict=True))
                for row in comparisons
                if not row[-1]
            ),
            None,
        )
    variables, rows = _rows(tree, max_rows, parser)
    table = _classify(variables, list(rows))
    result = Analysis(
        valid=table['classification'] == 'tautology',
        satisfiable=table['classification'] != 'contradiction',
    )
    if equivalent_to is not None:
        result['equivalent'] = witness is None
        if witness is not None:
            result['counterexample'] = witness
    if cnf:
        result['cnf'] = _normal_form(table, dnf=False, max_terms=max_terms)
    if dnf:
        result['dnf'] = _normal_form(table, dnf=True, max_terms=max_terms)
    return result


def assignments(
    count: int,
    max_rows: int,
) -> Iterator[tuple[bool, ...]]:
    """
    Check the assignment budget before generating any rows.

    Parameters
    ----------
    count : int
        Number of distinct propositions.
    max_rows : int
        Maximum number of assignments.

    Returns
    -------
    iterator of tuples
        False-first Boolean combinations.

    Raises
    ------
    ValueError
        If the budget is invalid or insufficient.
    """
    if not isinstance(max_rows, int) or isinstance(max_rows, bool) or max_rows < 1:
        raise ValueError('--max-rows must be a positive integer')
    size = 1 << count
    if size > max_rows:
        required = str(size) if count < 64 else f'2^{count}'
        noun = 'proposition' if count == 1 else 'propositions'
        raise ValueError(
            f'{count} {noun}: {required} rows required, exceeding the limit '
            f'of {max_rows}. Reduce the formula or increase --max-rows.',
        )
    return product((False, True), repeat=count)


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


def compile_predicate(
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
            operand = compile_predicate(child, names)
            return lambda values: not operand(values)
        case (str(op), left, right) if op in BINARY:
            combine = BINARY[op]
            lhs = compile_predicate(left, names)
            rhs = compile_predicate(right, names)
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
    parser = Parser(expression, facts.module, facts.signatures)
    tree = parser.parse()
    variables, rows = _rows(tree, max_rows, parser)
    return _classify(variables, list(rows))


# !SECTION
