"""Opt-in spatial algebra on a homogeneous domain."""

from .logic import Rule
from .modules import Signature
from .syntax import fields

PAIRS = {'inside': 'contains', 'left_of': 'right_of', 'above': 'below'}
INVERSE = (
    PAIRS
    | {b: a for a, b in PAIRS.items()}
    | {p: p for p in ('adjacent_to', 'intersects', 'disjoint_from')}
)


def install(
    module,
    block,
):
    for cls, s, node in block.mapping():
        domain = module.resolve(cls, 'class')
        node.check(
            s.startswith('[') and s.endswith(']'),
            'expected a list of spatial predicates',
        )
        names = set(fields(s[1:-1]))
        node.check(names <= INVERSE.keys(), 'unknown spatial predicate')
        names |= {INVERSE[p] for p in names}
        for p in sorted(names):
            full = module.namespace + '.' + p
            node.check(
                full not in module.signatures,
                'duplicate spatial predicate ' + p,
            )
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


def check(
    facts,
    proof,
):
    for p in facts.schema.get('spatial', []):
        ns, key = p.split('.')
        for op, x, y in proof:
            if op != p:
                continue
            if key in (*PAIRS, 'adjacent_to') and x == y:
                raise ValueError(f'spatial cycle: {x} {p} {y}')
            if key == 'disjoint_from' and (ns + '.intersects', x, y) in proof:
                raise ValueError(
                    f'spatial contradiction: {x} and {y} intersect and are disjoint',
                )
