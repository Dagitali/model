"""
:mod:`modellang_core.identity` module.

Bind persistent identities, explicit class/property equivalences, and
evidence.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from .lexical import ID
from .logic.horn import Atom, Rule
from .syntax import Facts, atom

if TYPE_CHECKING:
    from .modules import Module

# SECTION: FUNCTIONS


def uri(
    value: str,
) -> str:
    """
    Validate a resource identifier for graph exchange.

    Parameters
    ----------
    value : str
        Candidate absolute identifier.

    Returns
    -------
    str
        Validated absolute identifier.

    Raises
    ------
    ValueError
        If the value is not an absolute URI.
    """
    if value.startswith('<') and value.endswith('>'):
        value = value[1:-1]
    if not re.fullmatch(
        r'[A-Za-z][A-Za-z0-9+.\-]*:[^\s<>"{}|\\^\x60]+',
        value,
    ) or re.search(r'%(?![\da-fA-F]{2})', value):
        raise ValueError(f'invalid absolute URI {value!r}')
    parts = urlsplit(value)
    if parts.scheme in ('https', 'http') and not parts.hostname:
        raise ValueError('missing URI host')
    return value


def edge(
    rule: Rule,
) -> Atom | None:
    """
    Recognize a rule encoding a relationship between symbols.

    Parameters
    ----------
    rule : Rule
        Candidate identity rule.

    Returns
    -------
    tuple or None
        Relationship triple, or None for a different rule.
    """
    if len(rule.body) != 1:
        return None
    p, x, c = rule.body[0]
    q, y, d = rule.head
    if p == 'isa' and x == y and x.startswith('?') and not d.startswith('?'):
        return (q, c, d)
    return None


def align(
    entry: Module,
    modules: list[Module],
    facts: Facts,
    rules: list[Rule],
) -> None:
    """
    Link explicit equivalences and evidence across modules.

    Parameters
    ----------
    entry : Module
        Root module of the linked program.
    modules : sequence
        Modules sharing the linked identity map.
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.

    Raises
    ------
    ValueError
        If identifiers collide or an equivalence is invalid.
    """
    ids, base, equivs, evidence = {}, {}, set(), {}
    for m in modules:
        blocks = m.graph_blocks
        prefix = m.namespace + '.'
        root = (
            uri(blocks['base_uri'].text.partition(':')[2].strip())
            if 'base_uri' in blocks
            else 'urn:model:' + m.namespace + ':'
        )
        base[m.namespace] = root
        for k, kind in m.symbols.items():
            if kind in {'class', 'predicate', 'individual'} or (
                kind == 'formula predicate' and k in getattr(m, 'labels', {})
            ):
                ids[prefix + k] = (
                    root + ('' if root.endswith(('#', ':', '/')) else '#') + k
                )
        if 'uris' in blocks:
            for k, v, node in blocks['uris'].mapping():
                node.check(prefix + k in ids, f'unknown URI symbol {k}')
                node.leaf()
                ids[prefix + k] = uri(v)
        if 'equivalent' in blocks:
            for left, right, node in blocks['equivalent'].mapping():
                node.leaf()
                for target in (
                    right[1:-1].split(',')
                    if right.startswith('[') and right.endswith(']')
                    else [right]
                ):
                    target = target.strip()
                    try:
                        a, b = m.resolve(left, 'class'), m.resolve(target, 'class')
                        kind = 'class'
                    except ValueError:
                        a, b = (
                            m.resolve(left, 'predicate'),
                            m.resolve(target, 'predicate'),
                        )
                        kind = 'property'
                        sa, sb = facts.signatures[a], facts.signatures[b]
                        node.check(
                            (sa.kind, sa.domain, sa.range)
                            == (sb.kind, sb.domain, sb.range),
                            'equivalent properties require matching signatures',
                        )
                    node.check(a != b, 'self equivalence')
                    equivs.add((kind, *sorted((a, b))))
    if (
        len(set(ids.values())) != len(ids)
        or set(base.values()) & set(ids.values())
        or len(set(base.values())) != len(base)
    ):
        raise ValueError(
            'duplicate URI; use distinct identifiers and explicit equivalence',
        )
    assertions = set(facts)
    assertions.update(
        ('subclass', e[1], e[2]) for r in rules if (e := edge(r)) and e[0] == 'isa'
    )
    for kind, a, b in sorted(equivs):
        for x, y in ((a, b), (b, a)):
            f, g = (
                (('isa', '?x', x), ('isa', '?x', y))
                if kind == 'class'
                else ((x, '?x', '?y'), (y, '?x', '?y'))
            )
            rules.append(Rule(f'equivalent({x},{y})', (f,), g))
    for m in modules:
        block = m.graph_blocks.get('provenance')
        if not block:
            continue
        for key, _, node in block.mapping():
            data = {k: v for k, v, c in node.mapping() if c.leaf()}
            node.check(
                re.fullmatch(ID, key)
                and {'statement', 'source'}
                <= data.keys()
                <= {'statement', 'source', 'confidence', 'citation'},
                'expected statement, source and optional citation and confidence',
            )
            p, x, y = atom(data.pop('statement'))
            if p == 'subclass':
                triple = (p, m.resolve(x, 'class'), m.resolve(y, 'class'))
            elif p == 'isa':
                triple = (p, m.resolve(x, 'individual'), m.resolve(y, 'class'))
            else:
                pred = m.resolve(p, 'predicate')
                triple = (
                    pred,
                    m.resolve(x, 'individual'),
                    m.resolve(y, 'individual')
                    if facts.signatures[pred].kind == 'relation'
                    else y,
                )
            node.check(
                triple in assertions,
                'provenance must refer to an asserted fact or subclass edge',
            )
            data['source'] = uri(data['source'])
            if 'confidence' in data:
                value = data['confidence']
                node.check(
                    re.fullmatch(r'(?:0(?:[.]\d+)?|1(?:[.]0+)?)', value),
                    'confidence must be between 0 and 1',
                )
                data['confidence'] = (
                    value.rstrip('0').rstrip('.') if '.' in value else value
                )
            evidence[m.namespace + '.' + key] = {'statement': triple, **data}
    facts.schema.update(
        uris=ids,
        base_uri=base[entry.namespace],
        equivalent=sorted(equivs),
        provenance=evidence,
    )


# !SECTION
