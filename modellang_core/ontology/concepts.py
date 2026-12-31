"""
:mod:`modellang_core.ontology.concepts` module.

Lower hierarchical class descriptions into typed Horn rules and exclusions.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import TYPE_CHECKING

from ..language.records import Facts
from ..language.source import Node, fields
from ..lexical import ID, NATURAL, REF
from ..logic.horn import Atom, Proof, Rule, trace

if TYPE_CHECKING:
    from ..language.records import Module

# SECTION: CONSTANTS


KEYS = {'is', 'has', 'where', 'iff', 'implies', 'equivalent_to', 'disjoint_with'}


# !SECTION


# SECTION: FUNCTIONS


def check(
    facts: Facts,
    proof: Proof,
) -> None:
    """
    Reject incompatible memberships in the derived closure.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    proof : dict
        Derived atoms and their supporting evidence.

    Raises
    ------
    ValueError
        If the closure entails incompatible class memberships.
    """
    for kind, label, expr in facts.schema.get('formulas', ()):
        if kind == 'axiom' and '.disjoint_with(' in label:
            _, left, right = expr[2][1]
            x, y = left[3], right[3]
            for a in proof:
                b = ('isa', a[1], y)
                if a[0] == 'isa' and a[2] == x and b in proof:
                    title = f'{x} and {y} are disjoint'
                    if location := facts.premise_locations.get(label):
                        title += f' at {location}'
                    raise ValueError(
                        conflict(proof, [a, b], title, facts.premise_locations),
                    )


def conflict(
    proof: Proof,
    goals: list[Atom],
    title: str,
    locations: dict[str, str] | None = None,
) -> str:
    """
    Explain the premises behind a class conflict.

    Parameters
    ----------
    proof : dict
        Derived atoms and their supporting evidence.
    goals : sequence
        Conclusions whose supporting facts are needed.
    title : str
        Heading to display.
    locations : dict, optional
        Locations of the assertions and rules behind the conflict.

    Returns
    -------
    str
        Conflict heading and supporting statements.
    """
    lines = ['CONTRADICTION — ' + title]
    for a in trace(proof, goals):
        reason, parents = proof[a]
        if locations and reason in locations:
            reason = f'{reason} at {locations[reason]}'
        lines.append(
            f'{describe(a)} [{reason}]'
            if parents
            else f'Asserted: {describe(a)} [{reason}]',
        )
    return '\n'.join(lines)


def definition(
    owner: str,
    node: Node,
    facts: Facts,
    inherit: Callable[[str, str, int], None],
    clause: Callable[..., None],
) -> None:
    """
    Expand a class definition into inheritance and logical clauses.

    Parameters
    ----------
    owner : str
        Name of the owning declaration.
    node : Node
        Parsed declaration with its source location.
    facts : dict
        Ground assertions and associated schema metadata.
    inherit : callable
        Callback for subclass relationships.
    clause : callable
        Callback for generated Horn clauses.
    """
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
                facts.exclusions.append((owner, other, data[k][1].line))
                continue
            inherit(owner, other, data[k][1].line)
            if k == 'is':
                body.append(('isa', '?x', other))
            if k == 'equivalent_to':
                inherit(other, owner, data[k][1].line)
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
                    re.fullmatch(rf'true|false|{NATURAL}', val),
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


def describe(
    a: Atom,
) -> str:
    """
    Express a ground relationship in English.

    Parameters
    ----------
    a : tuple
        Predicate, subject, and object of the assertion.

    Returns
    -------
    str
        English statement of the relationship.
    """
    p, x, y = a
    if p == 'isa':
        return f'{x} is a {y}'
    if p.rsplit('.', 1)[-1] == 'part_of':
        return f'{x} is part of {y}'
    if p.rsplit('.', 1)[-1] == 'depends_on':
        return f'{x} depends on {y}'
    return f'{x} has {p} {y}'


def exclusions(
    module: Module,
) -> None:
    """
    Compile exclusions between disjoint classes.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.

    Raises
    ------
    ValueError
        If a disjointness declaration is inconsistent.
    """
    local = module.program[1]
    assert isinstance(local, Facts)
    for a, b, line in local.exclusions:
        x, y = sorted([module.resolve(a, 'class'), module.resolve(b, 'class')])
        if x == y:
            raise ValueError(f'{x} cannot be declared disjoint with itself')
        expr = (
            '∀',
            ('?x',),
            ('¬', ('∧', ('atom', 'isa', '?x', x), ('atom', 'isa', '?x', y))),
        )
        label = f'disjoint_with({x},{y})'
        item = ('axiom', f'{module.namespace}.{label}', expr)
        if item not in module.formulas:
            local.premise_lines[label] = line
            module.formulas.append(item)


def names(
    value: str,
    node: Node,
) -> list[str]:
    """
    Parse the class names in a declaration.

    Parameters
    ----------
    value : object
        Value to check or convert.
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    list
        Names in declaration order.
    """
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


def signatures(
    module: Module,
) -> None:
    """
    Validate the signatures used by class descriptions.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.

    Raises
    ------
    ValueError
        If a declaration duplicates or conflicts with another signature.
    """
    from ..language.records import Signature

    local = module.program[1]
    assert isinstance(local, Facts)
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


# !SECTION
