"""
:mod:`modellang_core.math.symbolic` module.

Typed open mathematical constraints and propositions in MODEL.
"""

from __future__ import annotations

from collections.abc import Iterator
from types import ModuleType
from typing import TYPE_CHECKING

from ..lexical import ID, NATURAL
from ..lexical import POSITIVE as POSITIVE

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

# SECTION: CONSTANTS


INT = rf'(?:{ID}|-?{NATURAL})'
PATTERNS = {
    'gt': (rf'({INT}) > ({INT})', 'ii'),
    'divides': (rf'({POSITIVE}) ∣ ({INT})', 'ii'),
    'member': (rf'({INT}) ∈ ({ID})', 'is'),
    'subset': (rf'({ID}) ⊆ ({ID})', 'ss'),
    'even': (rf'Even\(({INT})\)', 'i'),
    'prime': (rf'Prime\(({INT})\)', 'i'),
    'prop': (rf'({ID})', 'b'),
    'not': (rf'¬({ID})', 'b'),
    **{op: (rf'({ID}) {op} ({ID})', 'bb') for op in ('⇒', '⇔', '∨', '⊕', '∧')},
}


# !SECTION


# SECTION: FUNCTIONS


def formula(
    tree: tuple[str, ...],
    z: ModuleType,
) -> z3.BoolRef:
    """
    Translate a symbolic formula into a solver expression.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    z : module
        Solver bindings for symbolic operations.

    Returns
    -------
    z3.BoolRef
        Constraint for the requested relation.
    """
    op = tree[1]

    def term(
        t: str,
        sort: str,
    ) -> z3.ExprRef:
        """
        Resolve a literal or variable at the requested sort.

        Parameters
        ----------
        t : str
            Term or expression subtree being processed.
        sort : str
            Expected symbolic type of the term.

        Returns
        -------
        z3.ExprRef
            Solver term with the selected sort.
        """
        if '.' not in t:
            return z.IntVal(t)
        return {
            'i': z.Int,
            's': lambda x: z.Const(x, z.SetSort(z.IntSort())),
            'b': z.Bool,
        }[sort]('symbol:' + t)

    args = [term(t, s) for t, s in operands(tree)]
    a = args[0]
    if op == 'prop':
        return a
    if op == 'not':
        return z.Not(a)
    if op == 'even':
        return a % 2 == 0
    if op == 'prime':
        d = z.Int('prime_divisor')
        return z.And(a >= 2, z.Not(z.Exists([d], z.And(d >= 2, d < a, a % d == 0))))
    b = args[1]
    return {
        'gt': lambda: a > b,
        'divides': lambda: b % a == 0,
        'member': lambda: z.IsMember(a, b),
        'subset': lambda: z.IsSubset(a, b),
        '⇒': lambda: z.Implies(a, b),
        '⇔': lambda: a == b,
        '∨': lambda: z.Or(a, b),
        '⊕': lambda: z.Xor(a, b),
        '∧': lambda: z.And(a, b),
    }[op]()


def operands(
    tree: tuple[str, ...],
) -> Iterator[tuple[str, str]]:
    """
    Pair each bound operand with its declared solver sort.

    Parameters
    ----------
    tree : tuple of str
        Symbolic tag, operator, and qualified names or integer literals.

    Returns
    -------
    iterator of tuple
        Operand and sort pairs in source order.
    """
    return zip(tree[2:], PATTERNS[tree[1]][1], strict=True)


# !SECTION
