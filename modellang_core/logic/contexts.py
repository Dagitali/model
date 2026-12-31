"""
:mod:`modellang_core.logic.contexts` module.

Context-local propositional and integer proof obligations.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from contextlib import nullcontext
from typing import TYPE_CHECKING, Any

from ..language.source import Node, bullets
from ..lexical import ID
from ..parsing import COMPARISONS
from .proofs.solver import check_claim, core_labels

if TYPE_CHECKING:
    import z3

# SECTION: FUNCTIONS


def collect(
    blocks: dict[str, Node],
    *,
    locations: dict[tuple[str, str], Node] | None = None,
) -> dict[str, dict[str, Any]]:
    """
    Read local claims and proof requests by context.

    Parameters
    ----------
    blocks : dict
        Source sections indexed by header.
    locations : dict, optional
        Output mapping from context and field names to source declarations.

    Returns
    -------
    dict
        Premises and requests grouped by context.
    """
    contexts = {}
    if locations is None:
        locations = {}
    if 'contexts' in blocks:
        for name, _, node in blocks['contexts'].mapping():
            node.check(re.fullmatch(ID, name), 'invalid context')
            parent = None
            items = []
            for field, value, row in node.mapping():
                locations[name, field] = row
                if field == 'extends':
                    row.check(re.fullmatch(ID, value), 'expected one parent context')
                    parent = value
                elif field == 'assumes':
                    items = list(bullets(row))
                    row.check(items, 'empty assumptions')
                else:
                    row.fail('invalid context field ' + field)
            contexts[name] = dict(parent=parent, assumes=items, goals=[])
    if 'prove' in blocks:
        for name, _, node in blocks['prove'].mapping():
            if 'worlds' in blocks and name not in contexts:
                continue
            node.check(name in contexts and node.children, 'unknown context ' + name)
            locations[name, 'prove'] = node
            contexts[name]['goals'] = list(bullets(node))
    return contexts


def evaluate(
    contexts: dict[str, dict[str, Any]],
    *,
    locations: dict[tuple[str, str], Node] | None = None,
) -> list[tuple[str, str, list[str]]]:
    """
    Check obligations against the premises of their own contexts.

    Parameters
    ----------
    contexts : dict
        Context definitions and their local statements.
    locations : dict, optional
        Source declarations recorded by collect for diagnostics.

    Returns
    -------
    list
        Results for the local proof requests.

    Raises
    ------
    ValueError
        If inheritance, assumptions, or proof requests are invalid.
    """
    import z3 as z

    results = []
    if locations is None:
        locations = {}
    for name, data in contexts.items():
        path = []
        current = name
        while current:
            path.append(current)
            parent = contexts[current]['parent']
            if not parent:
                break
            row = locations.get((current, 'extends'))
            with row.locate_errors() if row else nullcontext():
                if parent not in contexts:
                    raise ValueError('unknown parent context ' + parent)
                if parent in path:
                    raise ValueError('cyclic context inheritance at ' + parent)
            current = parent
        types: dict[str, Callable[[str], z3.ExprRef]] = {}

        def symbol(
            s: str,
            kind: Callable[[str], z3.ExprRef],
            types: dict[str, Callable[[str], z3.ExprRef]] = types,
            name: str = name,
        ) -> z3.ExprRef:
            """
            Create a solver symbol with a consistent local type.

            Parameters
            ----------
            s : str
                Name of the context-local symbol.
            kind : callable
                Solver constructor for this symbol.
            types : dict, optional
                Type declarations in the current scope.
            name : str, optional
                Context name for diagnostics.

            Returns
            -------
            z3.ExprRef
                Typed symbol in the context namespace.

            Raises
            ------
            ValueError
                If the name already has an incompatible type.
            """
            if types.setdefault(s, kind) != kind:
                raise ValueError(f'{name}: incompatible type for {s}')
            return kind('ctx:' + s)

        def atom(
            text: str,
            name: str = name,
        ) -> z3.BoolRef:
            """
            Parse a Boolean literal or an integer comparison.

            Parameters
            ----------
            text : str
                Source text to interpret.
            name : str, optional
                Context name for diagnostics.

            Returns
            -------
            z3.ExprRef
                Boolean assertion for the parsed clause.

            Raises
            ------
            ValueError
                If the clause is outside the context expression grammar.
            """
            if m := re.fullmatch(rf'(¬?)({ID})', text):
                var = symbol(m[2], z.Bool)
                return z.Not(var) if m[1] else var
            if m := re.fullmatch(rf'({ID}) (=|>|<|≥|≤|≠) (-?[0-9]+)', text):
                x = symbol(m[1], z.Int)
                return COMPARISONS[m[2]](x, int(m[3]))
            raise ValueError(f'{name}: invalid contextual expression {text}')

        def expr(
            text: str,
        ) -> z3.BoolRef:
            """
            Compile an atomic assertion or implication.

            Parameters
            ----------
            text : str
                Source text to interpret.

            Returns
            -------
            z3.ExprRef
                Boolean expression for the complete statement.
            """
            if '⇒' not in text:
                return atom(text)
            left, right = text.split('⇒', 1)
            return z.Implies(
                z.And(*(atom(a.strip()) for a in left.split('∧'))),
                atom(right.strip()),
            )

        solver = z.Solver()
        solver.set(timeout=3000)
        labels: dict[str, str] = {}
        for owner in reversed(path):
            assumptions = locations.get((owner, 'assumes'))
            for index, statement in enumerate(contexts[owner]['assumes']):
                key = f'assumption_{len(labels)}'
                labels[key] = f'{owner} [{statement}]'
                row = assumptions.children[index] if assumptions else None
                with row.locate_errors() if row else nullcontext():
                    solver.assert_and_track(expr(statement), key)

        result = solver.check()
        if result != z.sat:
            reasons = core_labels(solver, labels) if result == z.unsat else []
            raise ValueError(
                f'{name}: inconsistent or inconclusive assumptions '
                + ', '.join(reasons),
            )
        goals = locations.get((name, 'prove'))
        for index, goal in enumerate(data['goals']):
            row = goals.children[index] if goals else None
            with row.locate_errors() if row else nullcontext():
                status, reasons = check_claim(solver, labels, expr(goal))
            results.append((status, f'{name} / {goal}', reasons))
    return results


# !SECTION
