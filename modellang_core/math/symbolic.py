"""
:mod:`modellang_core.math.symbolic` module.

Typed open mathematical constraints and propositions in MODEL.
"""

from __future__ import annotations

import re
from types import ModuleType
from typing import TYPE_CHECKING, Any

from ..logic.horn import ID
from ..syntax import Node

if TYPE_CHECKING:
    import z3

    from ..modules import Module

# SECTION: CONSTANTS


INT = rf'(?:{ID}|-?(?:0|[1-9][0-9]*))'
PATTERNS = {
    'gt': (rf'({INT}) > ({INT})', 'ii'),
    'divides': (rf'([1-9][0-9]*) ∣ ({INT})', 'ii'),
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


def collect(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Collect symbolic declarations and validate their constraints.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a constraint is unsupported or ill-typed.
    """
    types: dict[str, str] = {}
    labels = {r[1] for r in module.formulas} | {
        module.namespace + '.' + r.name for r in module.program[2]
    }
    for section, kind in (('constraints', 'axiom'), ('goals', 'theorem')):
        if section not in blocks:
            continue
        for key, expr, node in blocks[section].mapping():
            label = module.namespace + '.' + key
            node.check(
                re.fullmatch(ID, key) and label not in labels,
                'invalid or duplicate formula name',
            )
            labels.add(label)
            for op, (pattern, sorts) in PATTERNS.items():
                if m := re.fullmatch(pattern, expr):
                    terms = []
                    for t, sort in zip(m.groups(), sorts, strict=False):
                        if re.fullmatch(ID, t):
                            node.check(
                                t not in module.symbols
                                and types.setdefault(t, sort) == sort,
                                f'conflicting type for {t}',
                            )
                            t = module.namespace + '.' + t
                        terms.append(t)
                    module.formulas.append((kind, label, ('symbolic', op, *terms)))
                    break
            else:
                raise ValueError(f'line {node.line}: unsupported constraint {expr}')


def formula(
    tree: tuple[Any, ...],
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
    z3.ExprRef
        Constraint for the requested relation.
    """
    _, op, *names = tree

    def term(
        t: str,
        sort: str,
    ) -> z3.ExprRef:
        """
        Resolve a literal or variable at the requested sort.

        Parameters
        ----------
        t : object
            Term or expression subtree being processed.
        sort : object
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

    args = [term(t, s) for t, s in zip(names, PATTERNS[op][1], strict=False)]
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


# !SECTION
