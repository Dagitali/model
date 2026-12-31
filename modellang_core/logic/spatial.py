"""
:mod:`modellang_core.logic.spatial` module.

Opt-in spatial algebra on a homogeneous domain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..language.declarations import Signature
from ..language.syntax import Facts, Node, fields
from .horn import Proof, Rule

if TYPE_CHECKING:
    from ..language.resolution import Module

# SECTION: CONSTANTS


PAIRS = {'inside': 'contains', 'left_of': 'right_of', 'above': 'below'}
INVERSE = (
    PAIRS
    | {b: a for a, b in PAIRS.items()}
    | {p: p for p in ('adjacent_to', 'intersects', 'disjoint_from')}
)


# !SECTION


# SECTION: FUNCTIONS


def check(
    facts: Facts,
    proof: Proof,
) -> None:
    """
    Reject incompatible spatial relationships in the closure.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    proof : dict
        Derived atoms and their supporting evidence.

    Raises
    ------
    ValueError
        If the spatial closure contains a prohibited cycle or conflict.
    """
    predicates = facts.schema.get('spatial', [])
    for p in predicates:
        ns, key = p.split('.')
        intersects = f'{ns}.intersects'
        if key == 'disjoint_from' and intersects not in predicates:
            continue
        for op, x, y in proof:
            if op != p:
                continue
            if key in (*PAIRS, 'adjacent_to') and x == y:
                raise ValueError(f'spatial cycle: {x} {p} {y}')
            if key == 'disjoint_from' and (intersects, x, y) in proof:
                raise ValueError(
                    f'spatial contradiction: {x} and {y} intersect and are disjoint',
                )


def install(
    module: Module,
    block: Node,
) -> None:
    """
    Register spatial relations and their closure rules.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Root of the indented declarations to read.
    """
    for cls, s, node in block.mapping():
        with node.locate_errors():
            domain = module.resolve(cls, 'class')
        node.check(
            s.startswith('[') and s.endswith(']'),
            'expected a list of spatial predicates',
        )
        names: set[str] = set()
        for name in fields(s[1:-1]):
            node.check(name in INVERSE, f'unknown spatial predicate {name!r}')
            for relation in (name, INVERSE[name]):
                node.check(
                    module.namespace + '.' + relation not in module.signatures,
                    'duplicate spatial predicate ' + relation,
                )
                names.add(relation)
        for p in sorted(names):
            full = module.namespace + '.' + p
            with node.locate_errors():
                module.declare(p, 'predicate')
            module.signatures[full] = Signature('relation', domain, domain)
            rules = module.program[2]
            rules.append(
                Rule(f'inverse({p})', ((p, '?x', '?y'),), (INVERSE[p], '?y', '?x')),
            )
            if p in PAIRS:
                rules.append(
                    Rule(
                        f'transitive({p})',
                        ((p, '?x', '?y'), (p, '?y', '?z')),
                        (p, '?x', '?z'),
                    ),
                )


# !SECTION
