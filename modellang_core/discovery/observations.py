"""
:mod:`modellang_core.discovery.observations` module.

Measure support for class and relation candidates in the original facts.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..logic.horn import Proof

# SECTION: FUNCTIONS


def observations(
    goal: dict[str, Any],
    base: Proof,
    scope: str,
) -> (
    tuple[set[str], set[str]]
    | tuple[set[tuple[str, str]], set[tuple[str, str]]]
    | tuple[set[tuple[str, str, str]], set[tuple[str, str, str]]]
):
    """
    Partition observed instances for a proposed relationship.

    Parameters
    ----------
    goal : dict
        Proposed relationship and participating classes.
    base : dict
        Inferred facts available before testing the conjecture.
    scope : str
        Namespace or context that limits the operation.

    Returns
    -------
    tuple
        Two sets of supporting or conflicting observations.
    """
    names = goal.get('classes')
    if names:
        groups = [
            {x for p, x, y in base if p == 'isa' and y == scope + '.' + name}
            for name in names
        ]
        left = groups[0]
        right = set.intersection(*groups[1:])
        return (left if goal['kind'] != 'equivalence' else left | right), left & right
    if not (relation := goal.get('relation')):
        return set(), set()
    pairs = {(x, y) for p, x, y in base if p == relation}
    if goal['kind'] == 'symmetry':
        return pairs, {(x, y) for x, y in pairs if (y, x) in pairs}
    successors: defaultdict[str, set[str]] = defaultdict(set)
    for x, y in pairs:
        successors[x].add(y)
    triples = {(x, y, z) for x, y in pairs for z in successors.get(y, ())}
    return triples, {(x, y, z) for x, y, z in triples if (x, z) in pairs}


def summarize(
    row: dict[str, Any],
    base: Proof,
    scope: str,
) -> None:
    """
    Add empirical support and exact confidence without claiming a proof.

    Parameters
    ----------
    row : dict
        Candidate record to annotate.
    base : Proof
        Closure of the original premises.
    scope : str
        Namespace for local class names.
    """
    trials, hits = observations(row, base, scope)
    if 'classes' in row or 'relation' in row:
        support, total = len(hits), len(trials)
        row.update(
            support=support,
            trials=total,
            observations=sorted(hits),
            confidence=str(Fraction(support, total)) if total else None,
            status='SUPPORTED' if total and hits == trials else 'PROPOSED',
        )
    else:
        row['status'] = 'PROPOSED'


# !SECTION
