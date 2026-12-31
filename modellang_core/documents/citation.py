"""
:mod:`modellang_core.documents.citation` module.

Render cited MODEL statements and validate their passage references.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any, TypedDict

from ..kernel import require
from ..language.source import tree
from ..lexical import ID

# SECTION: PROTECTED CLASSES


class _Citations(TypedDict):
    """Associate a source document with its validated passage records."""

    file: str
    source: str
    passages: dict[str, dict[str, str | int]]


# !SECTION


# SECTION: FUNCTIONS


def citations(
    source: str,
) -> _Citations:
    """
    Read document references and their passage locations.

    Parameters
    ----------
    source : str
        MODEL text containing source references.

    Returns
    -------
    dict
        Source metadata and cited passages.
    """
    sections = {k: n for k, _, n in tree(source).mapping()}
    targets = set()
    for k in ('facts', 'is_a', 'rules', 'definitions', 'axioms', 'conjectures'):
        if k not in sections:
            continue
        for line in sections[k].children:
            if k == 'is_a':
                child, _, parents = line.text.partition(':')
                for parent in parents.strip().strip('[]').split(','):
                    targets.add(f'is_a / {child} is_a {parent.strip()}')
            elif k == 'conjectures':
                for field, v, _ in line.mapping():
                    if field == 'statement':
                        targets.add(f'conjectures / {line.text} {v}')
            else:
                targets.add(k + ' / ' + line.text.removeprefix('- '))
    root = {k: (v, n) for k, v, n in sections['citations'].mapping()}
    sections['citations'].check(
        root.keys() == {'file', 'source', 'passages'},
        'expected file, source and passages in citations',
    )

    def string(
        text: str,
    ) -> str:
        """
        Decode a quoted citation field.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        str
            Unescaped citation value.

        Raises
        ------
        ValueError
            If the field is not a nonempty JSON string.
        """
        value = json.loads(text)
        if not isinstance(value, str) or not value:
            raise ValueError('expected quoted text')
        return value

    uri = root['source'][0]
    require(re.fullmatch(r'urn:sha256:[0-9a-f]{64}', uri), 'invalid document digest')
    records: dict[str, dict[str, str | int]] = {}
    for key, _, node in root['passages'][1].mapping():
        fields = {k: v for k, v, n in node.mapping() if n.leaf()}
        node.check(
            re.fullmatch(ID, key)
            and {'quote', 'target', 'paragraph', 'start', 'end'}
            <= fields.keys()
            <= {
                'quote',
                'target',
                'paragraph',
                'start',
                'end',
                'heading',
                'replacement',
            },
            'invalid citation fields',
        )
        node.check(fields['target'] in targets, 'citation target missing or changed')
        for k in ('quote', 'heading', 'replacement'):
            if k in fields:
                fields[k] = string(fields[k])
        location = {k: fields[k] for k in ('paragraph', 'start', 'end')}
        node.check(
            all(v.isascii() and v.isdigit() for v in location.values()),
            'invalid source location',
        )
        span = {k: int(v) for k, v in location.items()}
        node.check(
            span['paragraph'] > 0
            and span['end'] - span['start'] == len(fields['quote']),
            'invalid citation span',
        )
        records[key] = {**fields, **span}
    return _Citations(file=string(root['file'][0]), source=uri, passages=records)


def quoted(
    text: str,
) -> str:
    """
    Quote a source value for inclusion in a citation.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    str
        Escaped string literal.
    """
    return json.dumps(text, ensure_ascii=True).replace('#', r'\u0023')


def render(
    name: str,
    source: dict[str, Any],
    rows: list[dict[str, Any]],
) -> str:
    """
    Render accepted statements with their source citations.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    source : dict
        Document identity and passage metadata.
    rows : sequence
        Records in the order in which they are processed.

    Returns
    -------
    str
        Ontology source with passage references.
    """
    require(re.fullmatch(ID, name), 'invalid ontology name')
    classes = set()
    individuals = set()
    endpoints = set()
    relations = set()
    attrs = set()
    definitions = {}
    edges = defaultdict(set)
    facts = set()
    sections = defaultdict(list)
    targets = {}
    seen: dict[tuple[str, tuple[str, ...], bool], str] = {}
    provenance = []
    uri = 'urn:sha256:' + source['sha256']

    def add(
        section: str,
        statement: str,
    ) -> str:
        """
        Append a statement and identify its section for later tracing.

        Parameters
        ----------
        section : str
            Name of the destination block.
        statement : str
            Native statement text.

        Returns
        -------
        str
            Reference to the appended statement.
        """
        sections[section].append(statement)
        return section + ' / ' + statement

    for row in rows:
        i = row['id']
        kind = row['kind']
        terms = row['terms']
        a, b = terms[:2]
        goal = row['role'] == 'conjecture'
        signature = (kind, tuple(terms), goal)
        if signature in seen:
            targets[i] = seen[signature]
            continue
        if kind in ('membership', 'negative'):
            classes.add(b)
            individuals.add(a)
            proposition = ('¬' if kind == 'negative' else '') + f'{b}({a})'
        elif kind in ('subclass', 'exclusion'):
            classes.update(terms)
            neg = '¬' if kind == 'exclusion' else ''
            proposition = f'∀ ?x. {a}(?x) ⇒ {neg}{b}(?x)'
        elif kind == 'definition':
            require(a not in definitions, 'competing definitions of ' + a)
            classes.update(terms)
            definitions[a] = (i, terms[1:])
        elif kind == 'rule':
            classes.update(terms)
            if goal:
                premises = ' ∧ '.join(f'{term}(?x)' for term in terms[:-1])
                proposition = f'∀ ?x. {premises} ⇒ {terms[-1]}(?x)'
        else:
            c = terms[2]
            if kind == 'relation':
                relations.add(b)
                individuals.add(c)
                if not goal:
                    endpoints.add(c)
            else:
                attrs.add(b)
            if kind == 'class_attribute':
                classes.add(a)
                edges[a].add('DocumentEntity')
            else:
                individuals.add(a)
                if not goal:
                    endpoints.add(a)
                proposition = f'{b}({a}, {c})'
        if goal:
            sections['conjectures'].append(f'{i}:\n    statement: {proposition}')
            target = f'conjectures / {i}: {proposition}'
        elif kind in ('exclusion', 'negative'):
            target = add('axioms', f'{i}: {proposition}')
        elif kind == 'definition':
            body = ' ∧ '.join(f'{term}(?x)' for term in terms[1:])
            target = f'definitions / {a}(?x): {body}'
        elif kind == 'rule':
            premises = ' ∧ '.join(f'?x is_a {term}' for term in terms[:-1])
            target = add('rules', f'{i}: {premises} ⇒ ?x is_a {terms[-1]}')
        elif kind == 'class_attribute':
            target = add('rules', f'{i}: ?x is_a {a} ⇒ ?x has_a {b} {c}')
        elif kind == 'subclass':
            edges[a].add(b)
            target = f'is_a / {a} is_a {b}'
            provenance.append((i, f'{a} subclass {b}'))
        else:
            fact = (
                f'{a} is_a {b}'
                if kind == 'membership'
                else f'{a} {b} {c}'
                if kind == 'relation'
                else f'{a} has_a {b} {c}'
            )
            facts.add(fact)
            target = 'facts / ' + fact
            provenance.append((i, fact))
        targets[i] = seen[signature] = target
    if attrs or relations:
        classes.add('DocumentEntity')
        facts.update(f'{x} is_a DocumentEntity' for x in endpoints)
    collisions = classes & individuals
    require(
        not collisions,
        'class and individual name collision: ' + ', '.join(sorted(collisions)),
    )
    sections['classes'] = ['- ' + x for x in sorted(classes - definitions.keys())]
    sections['individuals'] = ['- ' + x for x in sorted(individuals)]
    sections['is_a'] = [
        x + ': [' + ', '.join(sorted(ys)) + ']' for x, ys in sorted(edges.items())
    ]
    sections['facts'] = ['- ' + x for x in sorted(facts)]
    for k in sorted(attrs):
        sections['attributes'].append(
            k
            + ':\n    domain: DocumentEntity\n    range: Natural\n    cardinality: 0..1',
        )
    for k in sorted(relations):
        sections['relations'].append(
            k + ':\n    domain: DocumentEntity\n    range: DocumentEntity',
        )
    while definitions:
        ready = [
            x
            for x, (_, deps) in definitions.items()
            if not set(deps) & definitions.keys()
        ]
        require(ready, 'cyclic class definitions: ' + ', '.join(definitions))
        for x in ready:
            key, _ = definitions.pop(x)
            sections['definitions'].append(targets[key].split(' / ', 1)[1])
    for i, statement in provenance:
        sections['provenance'].append(
            f'{i}:\n    statement: {statement}\n    source: <{uri}>\n    citation: {i}',
        )
    lines = [f'ontology: {name}', 'version: 1']
    for section in (
        'classes',
        'individuals',
        'is_a',
        'attributes',
        'relations',
        'definitions',
        'facts',
        'rules',
        'axioms',
        'conjectures',
        'provenance',
    ):
        if items := sections.get(section):
            lines.append(f'{section}:')
            lines.extend(f'  {item}' for item in items)
    lines.extend(
        (
            'citations:',
            '  file: ' + quoted(source['file']),
            '  source: ' + uri,
            '  passages:',
        ),
    )
    for r in rows:
        lines.append('    ' + r['id'] + ':')
        for k in ('paragraph', 'start', 'end', 'heading', 'quote', 'replacement'):
            if k in r and r[k] != '':
                lines.append(
                    f'      {k}: '
                    + (quoted(r[k]) if isinstance(r[k], str) else str(r[k])),
                )
        lines.append('      target: ' + targets[r['id']])
    return '\n'.join(lines) + '\n'


# !SECTION
