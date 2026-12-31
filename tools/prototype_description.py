"""
:mod:`tools.prototype_description` module.

Classify named individuals in a positive description logic fragment.
"""

from collections import defaultdict

# SECTION: FUNCTIONS


def classify(
    memberships: set[tuple[str, str]],
    inclusions: set[tuple[str, str]],
    edges: set[tuple[str, str, str]],
    restrictions: set[tuple[str, str, str]],
) -> set[tuple[str, str]]:
    """
    Saturate atomic memberships using existing role witnesses.

    Parameters
    ----------
    memberships : set of pairs
        Individual and asserted concept.
    inclusions : set of pairs
        Subconcept and superconcept.
    edges : set of triples
        Subject, role, and object.
    restrictions : set of triples
        Role, required object concept, and implied subject concept.

    Returns
    -------
    set of pairs
        Entailed memberships. Missing pairs remain unknown.
    """
    parents: dict[str, set[str]] = defaultdict(set)
    incoming: dict[str, list[tuple[str, str]]] = defaultdict(list)
    implied: dict[tuple[str, str], set[str]] = defaultdict(set)
    for child, parent in inclusions:
        parents[child].add(parent)
    for subject, role, target in edges:
        incoming[target].append((subject, role))
    for role, filler, conclusion in restrictions:
        implied[role, filler].add(conclusion)

    known = set(memberships)
    pending = list(known)
    while pending:
        individual, concept = pending.pop()
        consequences = {(individual, parent) for parent in parents.get(concept, ())}
        consequences.update(
            (subject, conclusion)
            for subject, role in incoming.get(individual, ())
            for conclusion in implied.get((role, concept), ())
        )
        pending.extend(consequences - known)
        known.update(consequences)
    return known


# !SECTION
