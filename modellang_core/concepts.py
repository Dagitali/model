"""
Lower hierarchical class descriptions into typed Horn rules and exclusions.
"""

import re

from .logic import ID, Rule
from .syntax import REF, fields

KEYS = {'is', 'has', 'where', 'iff', 'implies', 'equivalent_to', 'disjoint_with'}


def names(
    value,
    node,
):
    items = (
        fields(value[1:-1])
        if value.startswith('[') and value.endswith(']')
        else [value]
    )
    node.check(
        len(set(items)) == len(items) and all(re.fullmatch(REF, s) for s in items),
        'expected a class or list of distinct classes',
    )
    return items


def definition(
    owner,
    node,
    facts,
    inherit,
    clause,
):
    data = {k: (v, n) for k, v, n in node.mapping()}
    for k, (_, n) in data.items():
        n.check(k in KEYS, f'unknown class field {k}')
    body = []
    member = ('isa', '?x', owner)
    for k in ('is', 'implies', 'equivalent_to', 'disjoint_with'):
        if k not in data:
            continue
        for other in names(*data[k]):
            if k == 'disjoint_with':
                facts.exclusions.append((owner, other))
                continue
            inherit(owner, other)
            if k == 'is':
                body.append(('isa', '?x', other))
            if k == 'equivalent_to':
                inherit(other, owner)
    for k in ('has', 'where'):
        if k not in data:
            continue
        for key, val, n in data[k][1].mapping():
            n.check(key != 'instance_of', 'reserved membership predicate')
            n.check(re.fullmatch(ID, key), 'expected local attribute name')
            if k == 'has':
                n.check(
                    val in {'Natural', 'PositiveInteger', 'Boolean'},
                    'expected a scalar type',
                )
                n.check(key not in facts.slots, f'duplicate attribute {key}')
                facts.slots[key] = (owner, val)
            else:
                n.check(
                    re.fullmatch(r'true|false|0|[1-9][0-9]*', val),
                    'expected Boolean or natural number',
                )
                facts.fixed.append((owner, key, val))
                a = (key, '?x', val)
                clause(f'has_a({owner},{key},{val})', (member,), a)
                body.append(a)
    if 'iff' in data:
        value, n = data['iff']
        n.check(value == 'true' and body, 'iff: true needs is or where conditions')
        clause(f'iff({owner})', tuple(body), member)


def signatures(
    module,
):
    from .modules import Signature

    local = module.program[1]
    prefix = module.namespace + '.'
    for key, (owner, kind) in local.slots.items():
        if prefix + key in module.signatures:
            raise ValueError(f'duplicate attribute {key}')
        module.declare(key, 'predicate')
        module.signatures[prefix + key] = Signature(
            'attribute',
            prefix + owner,
            kind,
            0,
            1,
        )
    for owner, key, value in local.fixed:
        if prefix + key not in module.signatures:
            module.declare(key, 'predicate')
            kind = 'Boolean' if value in ('true', 'false') else 'Natural'
            module.signatures[prefix + key] = Signature(
                'attribute',
                prefix + owner,
                kind,
                0,
                1,
            )
        sig = module.signatures[prefix + key]
        if sig.kind != 'attribute' or sig.maximum != 1:
            raise ValueError(f'{key}: where requires a single-valued attribute')
    p = prefix + 'part_of'
    if p in module.signatures and module.signatures[p].kind == 'relation':
        sig = module.signatures[p]
        if sig.domain != sig.range:
            raise ValueError('part_of needs a common domain and range')
        module.program[2].append(
            Rule(
                'transitive(part_of)',
                (('part_of', '?x', '?y'), ('part_of', '?y', '?z')),
                ('part_of', '?x', '?z'),
            ),
        )


def exclusions(
    module,
):
    for a, b in module.program[1].exclusions:
        x, y = sorted([module.resolve(a, 'class'), module.resolve(b, 'class')])
        if x == y:
            raise ValueError(f'{x} cannot be declared disjoint with itself')
        expr = (
            '∀',
            ('?x',),
            ('¬', ('∧', ('atom', 'isa', '?x', x), ('atom', 'isa', '?x', y))),
        )
        item = ('axiom', module.namespace + f'.disjoint_with({x},{y})', expr)
        if item not in module.formulas:
            module.formulas.append(item)


def trace(
    proof,
    goals,
):
    needed = set(goals)
    for a in reversed(proof):
        if a in needed:
            needed.update(proof[a][1])
    return [a for a in proof if a in needed]


def describe(
    a,
):
    p, x, y = a
    if p == 'isa':
        return f'{x} is a {y}'
    if p.rsplit('.', 1)[-1] == 'part_of':
        return f'{x} is part of {y}'
    if p.rsplit('.', 1)[-1] == 'depends_on':
        return f'{x} depends on {y}'
    return f'{x} has {p} {y}'


def conflict(
    proof,
    goals,
    title,
):
    lines = ['CONTRADICTION — ' + title]
    for a in trace(proof, goals):
        reason, parents = proof[a]
        lines.append(
            f'{describe(a)} [{reason}]'
            if parents
            else f'Asserted: {describe(a)} [{reason}]',
        )
    return '\n'.join(lines)


def check(
    facts,
    proof,
):
    for kind, label, expr in facts.schema.get('formulas', ()):
        if kind == 'axiom' and '.disjoint_with(' in label:
            _, left, right = expr[2][1]
            x, y = left[3], right[3]
            for a in proof:
                b = ('isa', a[1], y)
                if a[0] == 'isa' and a[2] == x and b in proof:
                    raise ValueError(
                        conflict(proof, [a, b], f'{x} and {y} are disjoint'),
                    )
