"""
:mod:`modellang_core.logic.arguments` module.

Explain propositional consequences of checked axioms and exhibit countermodels.
"""

from collections.abc import Iterator
from typing import Any, Literal, NotRequired, TypedDict

from ..language.records import Facts
from .truth_tables import DEFAULT_MAX_ROWS, assignments, compile_predicate

# SECTION: TYPE ALIASES

type Formula = tuple[Any, ...]
type Premises = list[tuple[str, Formula]]

# !SECTION


# SECTION: TYPED DICTIONARIES


class ArgumentReport(TypedDict):
    """Record a named conclusion, its derivation, and semantic evidence."""

    name: str
    kind: str
    status: Literal['VALID', 'INVALID']
    steps: list[str]
    satisfying: NotRequired[int]
    counterexample: NotRequired[dict[str, bool]]


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _argument(
    premises: Premises,
    goal: Formula,
    local_prefix: str,
    max_rows: int,
    *,
    formal: bool,
    kind: str,
    name: str,
) -> ArgumentReport:
    """
    Check one conclusion against only the assignments satisfying its premises.

    Parameters
    ----------
    premises : Premises
        Named axioms in declaration order.
    goal : Formula
        Resolved propositional conclusion.
    local_prefix : str
        Namespace prefix to omit when ordering propositions.
    max_rows : int
        Maximum number of assignments before filtering.
    formal : bool
        Retain local qualifiers when displaying the result.
    kind : str
        Declaration kind.
    name : str
        Qualified name of the conclusion.

    Returns
    -------
    ArgumentReport
        Steps with a satisfying count or the first counterexample.

    Raises
    ------
    ValueError
        If premises are inconsistent or the row limit is invalid or exceeded.
    """
    names: set[str] = set()
    tests = [compile_predicate(tree, names) for _, tree in premises]
    conclusion = compile_predicate(goal, names)
    keys = sorted(names, key=lambda key: key.removeprefix(local_prefix))
    prefix = '' if formal else local_prefix
    lines = [
        f'{i}. {_show(tree, prefix)} (axiom {name.removeprefix(prefix)})'
        for i, (name, tree) in enumerate(premises, 1)
    ]
    target = _show(goal, prefix)
    known = {tree: i for i, (_, tree) in enumerate(premises, 1)}
    models = 0
    for row in assignments(len(keys), max_rows):
        values = dict(zip(keys, row, strict=True))
        if not all(test(values) for test in tests):
            continue
        models += 1
        if not conclusion(values):
            witness = ', '.join(
                f'{key.removeprefix(prefix)} = {str(value).lower()}'
                for key, value in values.items()
            )
            lines.extend(
                [
                    f'INVALID: {target} does not follow.',
                    f'Counterexample: {witness or 'no variables'}.',
                    f'All premises are true and {target} is false.',
                ],
            )
            for _, tree in premises:
                if tree[0] == '⇒' and tree[1] == goal and tree[2] in known:
                    lines.append(
                        f'Affirming the consequent: {_show(tree[2], prefix)} can '
                        f'be true while {target} is false. The implication only rules '
                        'out a true antecedent with a false consequent.',
                    )
                    break
            return ArgumentReport(
                kind=kind,
                name=name,
                status='INVALID',
                steps=lines,
                counterexample=values,
            )
    if not models:
        raise ValueError('inconsistent premises')
    if goal in known:
        lines.append(f'{len(lines) + 1}. {target} (reiteration of {known[goal]})')
    else:
        start = len(lines)
        for tree, rule, first, second in _deductions(known, start):
            lines.append(
                f'{len(lines) + 1}. {_show(tree, prefix)} ({rule}, {first} and {second})',
            )
            if tree == goal:
                break
        else:
            del lines[start:]
            lines.append(
                f'{len(lines) + 1}. {target} (truth-table check, '
                f'{models} satisfying assignment{'s' if models != 1 else ''})',
            )
    lines.append(f'VALID: {target} follows.')
    return ArgumentReport(
        kind=kind,
        name=name,
        status='VALID',
        steps=lines,
        satisfying=models,
    )


def _deductions(
    premises: dict[Formula, int],
    count: int,
) -> Iterator[tuple[Formula, str, int, int]]:
    """
    Chain implications until no new conclusions follow by either rule.

    Parameters
    ----------
    premises : dict
        Established formulas and their step numbers.
    count : int
        Number of premise lines, including repeated formulas.

    Yields
    ------
    tuple
        New formula, rule name, and two supporting step numbers.
    """
    known = premises.copy()
    while True:
        size = len(known)
        for tree, step in list(known.items()):
            if tree[0] != '⇒':
                continue
            _, left, right = tree
            if left in known and right not in known:
                count += 1
                known[right] = count
                yield right, 'modus ponens', known[left], step
            negative = ('¬', right)
            if negative in known and ('¬', left) not in known:
                count += 1
                known['¬', left] = count
                yield ('¬', left), 'modus tollens', known[negative], step
        if len(known) == size:
            return


def _show(
    tree: Formula,
    prefix: str,
) -> str:
    """
    Display a validated formula with explicit grouping.

    Parameters
    ----------
    tree : Formula
        Parsed propositional formula.
    prefix : str
        Local namespace prefix to omit.

    Returns
    -------
    str
        Formula with qualified external symbols.
    """
    op = tree[0]
    if op == 'proposition':
        return str(tree[1]).removeprefix(prefix)
    if op == 'bool':
        return str(tree[1]).lower()
    if op == '¬':
        return '¬' + _show(tree[1], prefix)
    symbol = '→' if op == '⇒' else op
    return f'({_show(tree[1], prefix)} {symbol} {_show(tree[2], prefix)})'


# !SECTION


# SECTION: FUNCTIONS


def argument_reports(
    facts: Facts,
    *,
    formal: bool = False,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> list[ArgumentReport]:
    """
    Explain each lemma and theorem independently from the linked axioms.

    Parameters
    ----------
    facts : Facts
        Validated formula declarations.
    formal : bool, optional
        Retain fully qualified proposition and premise names.
    max_rows : int, optional
        Assignment limit per argument.

    Returns
    -------
    list of dict
        One explanation per conclusion in declaration order.

    Raises
    ------
    ValueError
        If a conclusion is missing, the theory is inconsistent or outside
        the propositional fragment, or the row limit is invalid or exceeded.
    """
    formulas = facts.schema['formulas']
    premises = [(name, tree) for kind, name, tree in formulas if kind == 'axiom']
    local_prefix = facts.module.namespace + '.'
    reports = []
    for kind, name, tree in formulas:
        if kind == 'axiom':
            continue
        if kind not in ('lemma', 'theorem'):
            raise ValueError('explain requires propositional axioms and conclusions')
        reports.append(
            _argument(
                premises,
                tree,
                local_prefix,
                max_rows,
                formal=formal,
                kind=kind,
                name=name,
            ),
        )
    if not reports:
        raise ValueError('explain requires a lemma or theorem')
    return reports


def explain_arguments(
    facts: Facts,
    *,
    formal: bool = False,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> str:
    """
    Render checked propositional reports in declaration order.

    Parameters
    ----------
    facts : Facts
        Validated declarations.
    formal : bool, optional
        Keep qualified names.
    max_rows : int, optional
        Assignment limit per conclusion.

    Returns
    -------
    str
        Traditional text explanations.
    """
    reports = argument_reports(facts, formal=formal, max_rows=max_rows)
    return '\n\n'.join(
        f'{r['kind'].title()} {r['name']}\n' + '\n'.join(r['steps']) for r in reports
    )


# !SECTION
