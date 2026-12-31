"""
:mod:`modellang_core.language.constraints` module.

Check rule heads and validate derived facts against domain constraints.
"""

from __future__ import annotations

from collections import defaultdict
from typing import cast

from ..logic.horn import Atom, Proof, Rule
from .records import SCALARS, Facts, Signature
from .source import source_level

# SECTION: FUNCTIONS


def check_heads(
    rules: list[Rule],
    signatures: dict[str, Signature],
) -> None:
    """
    Check rule variables even when the current facts yield no matches.

    Parameters
    ----------
    rules : sequence
        Horn clauses available for inference.
    signatures : dict
        Predicate declarations available to the parser.

    Raises
    ------
    ValueError
        If the premises do not establish the required variable types.
    """
    parents = {'PositiveInteger': {'Natural'}}
    for r in rules:
        p, x, cls = r.head
        if p == 'isa' and len(r.body) == 1 and x.startswith('?'):
            op, subject, child = r.body[0]
            if op == 'isa' and subject == x:
                parents.setdefault(child, set()).add(cls)

    def covered(
        types: set[str],
        expected: str,
    ) -> bool:
        """
        Check whether the available types cover the required type.

        Parameters
        ----------
        types : set of str
            Type declarations in the current scope.
        expected : object
            Value required by the caller.

        Returns
        -------
        bool
            Whether the expected type is established.
        """
        todo = list(types)
        seen = set()
        while todo:
            t = todo.pop()
            if t == expected:
                return True
            if t not in seen:
                seen.add(t)
                todo.extend(parents.get(t, ()))
        return False

    for r in rules:
        p, x, y = r.head
        if p.removeprefix('¬') == 'isa':
            continue
        known: defaultdict[str, set[str]] = defaultdict(set)
        for op, a, b in r.body:
            if op.startswith('¬'):
                continue
            if op == 'isa':
                known[a].add(b)
            else:
                known[a].add(signatures[op].domain)
                known[b].add(signatures[op].range)
        sig = signatures[p.removeprefix('¬')]
        for token, expected in [(x, sig.domain), (y, sig.range)]:
            if token.startswith('?') and not covered(known[token], expected):
                raise ValueError(
                    f'{r.name}: body does not establish {expected} for {token}',
                )


def scalar(
    value: str,
    target: str,
) -> bool:
    """
    Check whether a literal belongs to the requested scalar type.

    Parameters
    ----------
    value : str
        Literal or identifier from the source.
    target : str
        Required type for the term.

    Returns
    -------
    bool
        Whether the literal satisfies the scalar type.
    """
    if target == 'Boolean':
        return value in ('true', 'false')
    return value.isdecimal() and (target != 'PositiveInteger' or value != '0')


def validate(
    facts: dict[Atom, str],
    proof: Proof,
) -> None:
    """
    Validate cardinality and type constraints after inference.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    proof : dict
        Derived atoms and their supporting evidence.

    Raises
    ------
    ValueError
        If the inferred snapshot violates a schema constraint.
    """
    signatures = getattr(facts, 'signatures', {})
    semantic = source_level(getattr(facts, 'schema', {}).get('version')) >= 17
    if semantic:
        from ..ontology.concepts import check, conflict

        # Linked snapshots carry a schema, while legacy programs use a dict.
        linked = cast(Facts, facts)
        check(linked, proof)
        if linked.schema.get('spatial'):
            from ..logic import spatial

            spatial.check(linked, proof)
    if ages := getattr(facts, 'geology_ages', None):
        from ..science.geology import validate as validate_geology

        validate_geology(ages, proof)
    if getattr(facts, 'has_biology', False):
        from ..science.biology import validate as validate_biology

        validate_biology(proof)
    if not signatures:
        return
    members: defaultdict[str, set[str]] = defaultdict(set)
    values: defaultdict[tuple[str, str], set[str]] = defaultdict(set)
    for p, x, y in proof:
        if p.startswith('¬'):
            continue
        if p == 'isa':
            members[y].add(x)
        else:
            values[p, x].add(y)
    errors = []
    for (p, x), ys in sorted(values.items()):
        sig = signatures[p]
        if x not in members.get(sig.domain, ()):
            errors.append(f'{p}: {x} lacks domain {sig.domain}')
        for y in sorted(ys):
            if not (
                scalar(y, sig.range)
                if sig.range in SCALARS
                else y in members.get(sig.range, ())
            ):
                errors.append(f'{p}: {y} violates range {sig.range} for {x}')
    for p, sig in sorted(signatures.items()):
        for x in sorted(members.get(sig.domain, ())):
            n = len(values.get((p, x), ()))
            if n < sig.minimum or (sig.maximum is not None and n > sig.maximum):
                if semantic and sig.maximum == 1 and n > 1:
                    goals = [(p, x, v) for v in sorted(values[p, x])]
                    raise ValueError(
                        conflict(
                            proof,
                            goals,
                            f'{x} has incompatible values of {p}: '
                            + ', '.join(a[2] for a in goals),
                        ),
                    )
                upper = sig.maximum if sig.maximum is not None else '*'
                errors.append(f'{x} {p}: cardinality {sig.minimum}..{upper}, found {n}')
    if errors:
        raise ValueError('schema violations:\n' + '\n'.join(errors))


# !SECTION
