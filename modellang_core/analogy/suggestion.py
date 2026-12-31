"""
:mod:`modellang_core.analogy.suggestion` module.

Rank structural matches without authorizing theorem transfer.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from ..kernel import require
from .mapping import bind, replace, symbols
from .theory import Term, Theory, local

# SECTION: FUNCTIONS


def profiles(
    theory: Theory,
) -> tuple[dict[str, Counter[Term]], dict[tuple[Any, ...], set[str]]]:
    """
    Collect structural profiles and dependencies by symbol.

    Parameters
    ----------
    theory : Theory
        Theory whose structural features are compared.

    Returns
    -------
    tuple
        Feature profiles and their symbol dependencies.
    """
    dependencies = {}
    # Include argument positions, repeated references, and edge direction.
    profiles: dict[str, Counter[Term]] = {x: Counter() for x in theory.types}
    for feature in sorted(theory.features, key=repr):
        involved = theory.types.keys() & symbols(feature)
        dependencies[feature] = involved
        for x in involved:
            profile = replace(
                feature,
                {k: ('here' if k == x else theory.types[k]) for k in involved},
            )
            profiles[x][profile] += 1
    return profiles, dependencies


def suggest_analogies(
    source: str | Path,
    target: str | Path,
    *,
    pins: dict[str, str] | None = None,
    limit: int = 5,
) -> dict[str, object]:
    """
    Rank candidate symbol mappings between two theories.

    Parameters
    ----------
    source : str or Path
        Source ontology file.
    target : str or Path
        Independent target ontology file.
    pins : dict, optional
        Required source-to-target symbol pairs.
    limit : int, optional
        Maximum candidates to return, from one through twenty.

    Returns
    -------
    dict[str, object]
        Ranked proposals with tie and pruning information.

    Raises
    ------
    ValueError
        If the theories, pins, or search limits are incompatible.
    """
    require(
        isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= 20,
        'limit must be 1 through 20',
    )
    a, b = Theory(source), Theory(target)
    require(
        len(a.types) <= 32 and len(b.types) <= 64,
        'suggestion limit is 32 source and 64 target symbols',
    )
    require(a.path != b.path, 'choose two independent ontology files')
    seed = bind(a, b, pins or {}, False)
    require(
        not (Counter(a.types.values()) - Counter(b.types.values())),
        'not enough matching target symbols for an injective map',
    )
    left, dependencies = profiles(a)
    right, _ = profiles(b)
    choices = {
        x: sorted(
            y
            for y in b.types
            if b.types[y] == kind
            and (
                kind != 'attribute'
                or a.prover.signatures[x].range == b.prover.signatures[y].range
            )
        )
        for x, kind in a.types.items()
    }
    orders = sorted(
        a.types.keys() - seed.keys(),
        key=lambda x: (len(choices[x]), -sum(left[x].values()), x),
    )
    weights = {
        (x, y): sum((left[x] & right[y]).values()) for x in orders for y in choices[x]
    }
    # A feature contributes once, when its last symbol is bound.
    position = {x: i for i, x in enumerate(orders)}
    ready: dict[int, list[tuple[Term, ...]]] = {i: [] for i in range(-1, len(orders))}
    for feature, involved in dependencies.items():
        last = max((position.get(x, -1) for x in involved), default=-1)
        ready[last].append(feature)

    def score(
        stage: int,
        mapping: dict[str, str],
    ) -> int:
        """
        Count the translated features present in the target theory.

        Parameters
        ----------
        stage : int
            Index of the last source symbol assigned so far.
        mapping : dict
            Substitutions keyed by the original symbols.

        Returns
        -------
        int
            Number of matched features.
        """
        return sum(replace(t, mapping) in b.features for t in ready[stage])

    beam = [(seed, 0, score(-1, seed))]
    pruned = False
    for stage, x in enumerate(orders):
        expanded = []
        for mapping, weight, matched in beam:
            for y in choices[x]:
                if y in mapping.values():
                    continue
                current = mapping | {x: y}
                local_weight = weight + weights[x, y]
                expanded.append(
                    (matched + score(stage, current), local_weight, current),
                )
        expanded.sort(key=lambda r: (-r[0], -r[1], tuple(r[2].values())))
        pruned |= len(expanded) > 64
        beam = [(m, w, count) for count, w, m in expanded[:64]]
    require(beam, 'no compatible mapping found')
    ranked = []
    for mapping, w, matched in beam:
        ranked.append(
            dict(
                map={local(k): local(v) for k, v in sorted(mapping.items())},
                matched=matched,
                features=len(a.features),
                neighborhood=w,
            ),
        )
    tied = sum(
        (r['matched'], r['neighborhood'])
        == (ranked[0]['matched'], ranked[0]['neighborhood'])
        for r in ranked
    )
    return dict(
        source=a.info,
        target=b.info,
        status='PROPOSED',
        best_ties=tied,
        pruned=pruned,
        candidates=ranked[:limit],
    )


# !SECTION
