"""
:mod:`modellang_core.ontology.identity` module.

Bind persistent identities, explicit class/property equivalences, and
evidence.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from ..language.diagnostics import SourceError
from ..language.records import Facts
from ..language.source import atom
from ..lexical import ID
from ..logic.horn import Atom, Rule

if TYPE_CHECKING:
    from ..language.records import Module, Signature

# SECTION: FUNCTIONS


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
    by_namespace = {module.namespace: module for module in modules}

    def origin(
        name: str,
    ) -> str:
        """
        Locate the declaration behind a qualified property.

        Parameters
        ----------
        name : str
            Resolved property name.

        Returns
        -------
        str
            Qualified name, file, and declaration line.
        """
        namespace, key = name.split('.', 1)
        owner = by_namespace[namespace]
        line = owner.declaration_lines.get(key, owner.namespace_line)
        return f'{name} at {owner.path or '<stdin>'}:{line}'

    ids, base = identifiers(modules)
    equivs, evidence = set(), {}
    for m in modules:
        blocks = m.graph_blocks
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
                        if (sa.kind, sa.domain, sa.range) != (
                            sb.kind,
                            sb.domain,
                            sb.range,
                        ):
                            raise SourceError(
                                m.path,
                                m.source,
                                f'line {node.line}: equivalent properties require matching signatures: '
                                f'{origin(a)} ({sa.kind}, {sa.domain}, {sa.range}) and '
                                f'{origin(b)} ({sb.kind}, {sb.domain}, {sb.range})',
                            ) from None
                    node.check(a != b, 'self equivalence')
                    equivs.add((kind, *sorted((a, b))))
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
            sign = '¬' if p.startswith('¬') else ''
            p = p.removeprefix('¬')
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
            if sign:
                triple = (sign + triple[0], *triple[1:])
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


def identifiers(
    modules: list[Module],
) -> tuple[dict[str, str], dict[str, str]]:
    """
    Resolve URI overrides before comparing identifiers across dictionaries.

    Parameters
    ----------
    modules : list of Module
        Linked modules in dependency order.

    Returns
    -------
    tuple
        Term identifiers and namespace bases.

    Raises
    ------
    SourceError
        If a URI is invalid, unresolved, or assigned more than once.
    """
    ids: dict[str, str] = {}
    bases: dict[str, str] = {}
    type Shape = str | Signature | tuple[str, ...]
    owners: dict[str, tuple[str, str, Shape]] = {}
    for module in modules:
        blocks = module.graph_blocks
        namespace = module.namespace
        line = module.namespace_line
        root = f'urn:model:{namespace}:'
        overrides: dict[str, tuple[str, int]] = {}
        try:
            if base := blocks.get('base_uri'):
                line = base.line
                with base.locate_errors():
                    root = uri(base.text.partition(':')[2].strip())
            terms = {
                key: kind
                for key, kind in module.symbols.items()
                if kind in {'class', 'predicate', 'individual'}
                or (
                    kind == 'formula predicate' and key in getattr(module, 'labels', {})
                )
            }
            if explicit := blocks.get('uris'):
                for key, value, node in explicit.mapping():
                    node.check(key in terms, f'unknown URI symbol {key}')
                    node.leaf()
                    with node.locate_errors():
                        overrides[key] = uri(value), node.line
        except ValueError as exc:
            raise SourceError(module.path, module.source, str(exc)) from None

        bases[namespace] = root
        prefix = root if root.endswith(('#', ':', '/')) else root + '#'
        entries: dict[str, tuple[str, int, Shape]] = {
            namespace: (root, line, 'namespace'),
        }
        for key, kind in terms.items():
            name = f'{namespace}.{key}'
            identifier, number = overrides.get(
                key,
                (prefix + key, module.declaration_lines.get(key, line)),
            )
            ids[name] = identifier
            signature = (
                module.predicate_types.get(name) or module.signatures.get(name) or kind
            )
            entries[name] = identifier, number, signature
        for name, (identifier, number, signature) in entries.items():
            location = f'{module.path or '<stdin>'}:{number}'
            if identifier in owners:
                other, origin, previous = owners[identifier]
                detail = (
                    f'; incompatible signatures {previous} and {signature}'
                    if previous != signature
                    else ''
                )
                raise SourceError(
                    module.path,
                    module.source,
                    f'line {number}: duplicate URI {identifier} for {name} at {location}'
                    f' and {other} at {origin}{detail}',
                )
            owners[identifier] = name, location, signature
    return ids, bases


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


# !SECTION
