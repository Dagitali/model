"""
:mod:`modellang_core.document` module.

Offline English document extraction, reproducible review, and source tracing.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from functools import partial
from pathlib import Path
from typing import Any, TypedDict
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .kernel import require
from .lexical import ID
from .natural_language.passages import concept
from .syntax import tree

# SECTION: CONSTANTS


LIMIT = 8 * 1024 * 1024
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
RELATIONS = {
    'is part of': 'part_of',
    'depends on': 'depends_on',
    'contains': 'contains',
    'owns': 'owns',
    'teaches': 'teaches',
    'is a member of': 'member_of',
    'works for': 'works_for',
    'is located in': 'located_in',
}
NAME = r'[A-Z][A-Za-z0-9_]*(?: [A-Z][A-Za-z0-9_]*){0,2}'
WORD = r'[A-Za-z][A-Za-z0-9_]*'
TERM = rf'{WORD}(?: {WORD}){{0,2}}'
ART = r'(?:(?:a|an) )?'
REFERENCE = r'(?i:he|she|they|them|this|that|it|these|those|we|you|i|someone|somebody|everyone|something|anyone|nobody|one|either|both|all|some|each|every|no|the)'
UNSAFE = r'\b(?:potential|alleged|possible|suspected|former|future|purported|presumed|prospective|supposed|aspiring|may|might|possibly|likely|probably|could|reportedly|allegedly|perhaps|sometimes|usually|often|typically|generally|can|must|should|believes?|claims?|according to|seems?|suggests?)\b'


# !SECTION


# SECTION: CLASSES


class _Citations(TypedDict):
    """Associate a source document with its validated passage records."""

    file: str
    source: str
    passages: dict[str, dict[str, str | int]]


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def data_file(
    path: str | Path,
) -> tuple[str, dict[str, Any]]:
    """
    Decode a document and capture its source metadata.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.

    Returns
    -------
    tuple
        Decoded contents and source metadata.

    Raises
    ------
    ValueError
        If the document cannot be decoded in a supported format.
    """
    path = Path(path)
    require(path.stat().st_size <= LIMIT, 'document exceeds 8 MiB')
    raw = path.read_bytes()
    ext = path.suffix.lower()
    require(
        ext in {'.txt', '.md', '.markdown', '.docx'},
        'expected TXT, Markdown or DOCX',
    )
    if ext == '.docx':
        try:
            with ZipFile(io.BytesIO(raw)) as z:
                info = z.getinfo('word/document.xml')
                require(info.file_size <= LIMIT, 'DOCX body exceeds 8 MiB')
                xml = z.read(info)
            require(
                b'<!DOCTYPE' not in xml.upper()
                and b'<!ENTITY' not in xml.upper()
                and b'\x00' not in xml,
                'unsupported XML declaration',
            )
            root = ET.fromstring(xml)
            body = root.find(W + 'body')
            if body is None:
                raise ValueError('missing document body')
            require(
                not any(
                    e.tag in (W + 'ins', W + 'del', W + 'moveFrom', W + 'moveTo')
                    for e in body.iter()
                ),
                'resolve tracked changes before extracting',
            )
            paras = []
            for p in body.iter(W + 'p'):
                s = ''.join(
                    (e.text or '') if e.tag == W + 't' else ' '
                    for e in p.iter()
                    if e.tag in (W + 't', W + 'tab', W + 'br')
                )
                style = p.find(W + 'pPr/' + W + 'pStyle')
                if style is not None and style.get(W + 'val', '').lower().startswith(
                    ('heading', 'title'),
                ):
                    s = '# ' + s
                paras.append(s)
            text = '\n\n'.join(paras)
        except (KeyError, BadZipFile, ET.ParseError, RuntimeError) as e:
            raise ValueError('invalid DOCX body') from e
    else:
        text = raw.decode('utf-8-sig')
    return text, dict(
        file=path.name,
        sha256=hashlib.sha256(raw).hexdigest(),
        format=ext[1:],
    )


def sentences(
    text: str,
    fmt: str,
) -> Iterator[dict[str, Any]]:
    """
    Iterate over sentences with paragraph and source offsets.

    Parameters
    ----------
    text : str
        Source text to interpret.
    fmt : str
        Source or serialization format.

    Yields
    ------
    dict
        Sentence record with source offsets.
    """
    heading = ''
    markdown = fmt in ('md', 'markdown')
    fence = ''
    paragraph = offset = end = 0
    start: int | None = None

    def flush() -> Iterator[dict[str, Any]]:
        """
        Emit the accumulated paragraph with its heading and offsets.

        Yields
        ------
        dict
            Record for the current paragraph.
        """
        nonlocal paragraph, start
        if start is None:
            return
        paragraph += 1
        base, start = start, None
        chunk = text[base:end]
        pattern = r'\S[\s\S]*?(?:[.!?]+(?=\s|$)|\Z)'
        if markdown and chunk.startswith('>'):
            pattern = r'[\s\S]+'
        for m in re.finditer(pattern, chunk):
            quote = m[0].rstrip()
            yield dict(
                paragraph=paragraph,
                heading=heading,
                start=base + m.start(),
                end=base + m.start() + len(quote),
                quote=quote,
            )

    for lineno, raw in enumerate(text.splitlines(keepends=True)):
        pos = offset
        offset += len(raw)
        s = raw.strip()
        if markdown and re.match(r' {4}| {0,3}\t', raw):
            yield from flush()
            continue
        if fence:
            if s.startswith(fence) and not s.lstrip(fence[0]):
                fence = ''
            continue
        if markdown and (opening := re.match(r'`{3,}|~{3,}', s)):
            yield from flush()
            fence = opening[0]
            continue
        if not s or fmt != 'txt' and re.match(r'^#{1,6} ', s):
            yield from flush()
            if s:
                heading = s.lstrip('# ').strip()
            continue
        if fmt == 'docx':
            paragraph = lineno // 2
        bullet = re.match(r'^(?:[-*+] |\d+[.)] )\s*', s)
        isolated = bool(bullet) or s.startswith('>')
        if isolated:
            yield from flush()
        if start is None:
            start = pos + len(raw) - len(raw.lstrip())
            if bullet:
                start += bullet.end()
        end = pos + len(raw.rstrip())
        if isolated or fmt == 'docx':
            yield from flush()
    require(not fence, 'unterminated Markdown code block')
    yield from flush()


def noun(
    raw: str,
    plural: bool = False,
) -> str:
    """
    Normalize a noun phrase to a MODEL identifier.

    Parameters
    ----------
    raw : str
        Unprocessed text of the noun phrase.
    plural : bool, optional
        Whether the input denotes a plural noun.

    Returns
    -------
    str
        Class identifier derived from the phrase.
    """
    words = raw.split()
    require(
        re.fullmatch(TERM, raw)
        and not re.search(
            r'\b(?:is|are|has|or|and|not|never|a|an|the|of|in|with|from|only|if|then|some|all|no|but|as|for|by|at|to|without|every|each|which|who|also|than|very|always)\b',
            raw,
            re.I,
        ),
        'unclear class phrase',
    )
    if plural:
        w = words[-1].lower()
        words[-1] = {
            'rhombuses': 'rhombus',
            'vertices': 'vertex',
            'indices': 'index',
            'matrices': 'matrix',
            'axes': 'axis',
            'species': 'species',
        }.get(w, concept(w, True))
    result = ''.join(concept(w) for w in words)
    require(
        result not in {'DocumentEntity', 'Natural', 'PositiveInteger', 'Boolean'},
        'reserved class identifier',
    )
    return result


def person(
    text: str,
) -> str:
    """
    Join the components of a person's name.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    str
        Identifier with spaces removed.
    """
    require(
        re.fullmatch(NAME, text)
        and not re.match(REFERENCE + r'\b', text)
        and text != 'DocumentEntity',
        'name the individual explicitly',
    )
    return text.replace(' ', '')


def extract(
    sentence: str,
    heading: str = '',
) -> dict[str, Any]:
    """
    Extract a candidate statement from a sentence in context.

    Parameters
    ----------
    sentence : str
        Complete sentence to analyze.
    heading : str, optional
        Heading associated with the source passage.

    Returns
    -------
    dict
        Proposed statement and extracted terms.

    Raises
    ------
    ValueError
        If the sentence uses unsupported wording.
    """
    s = ' '.join(sentence.split()).rstrip('.')
    require(0 < len(s) <= 500, 'empty or long sentence')
    require(
        not re.search(
            r'\b(?:rumou?rs?|speculation|uncertain|unverified|reported claims|quotations?)\b',
            heading,
            re.I,
        ),
        'unverified section',
    )
    goal = bool(
        re.search(
            r'\b(?:conjectures?|hypotheses|hypothesis|questions?|theorems?|exercises?)\b',
            heading,
            re.I,
        ),
    )
    if m := re.match(
        r'(?i)^(?:conjecture(?:\s+that|:)|prove that|hypothesis:|we conjecture that)\s+',
        s,
    ):
        goal = True
        s = s[m.end() :]
    if m := re.fullmatch(rf'Is ({NAME}) (?:a|an) ({TERM})\?', s):
        goal = True
        s = f'{m[1]} is a {m[2]}'
    require(not re.search(UNSAFE, s, re.I), 'qualified or attributed claim')
    require(
        not re.search(r'\b(?:or|either|unless|except|but)\b', s, re.I),
        'alternatives or exceptions need review',
    )
    require(
        not re.match(
            r'(?i)^(?:he|she|they|it|this|that|these|those|we|you|i|someone|something(?! is .* if and only if it is )|anyone|one|the)\b',
            s,
        ),
        'name the referent explicitly',
    )

    match = partial(re.fullmatch, string=s, flags=re.I | re.ASCII)

    def row(
        kind: str,
        *terms: str,
    ) -> dict[str, Any]:
        """
        Record a candidate's kind, terms, and source evidence.

        Parameters
        ----------
        kind : str
            Category of declaration or operation.
        *terms : str
            Terms in statement order.

        Returns
        -------
        dict
            Candidate record linked to the current passage.
        """
        require(
            not goal
            or kind
            in {
                'membership',
                'subclass',
                'negative',
                'exclusion',
                'rule',
                'attribute',
                'relation',
            },
            'unsupported conjecture',
        )
        return dict(
            kind=kind,
            terms=list(terms),
            role='conjecture' if goal else 'premise',
        )

    if m := match(
        rf'If (?:something|someone|an object) is {ART}({TERM})(?: and (?:is )?{ART}({TERM}))?,? then (?:it|they) (?:is|are) {ART}({TERM})',
    ):
        return row('rule', *[noun(x) for x in m.groups() if x])
    if m := match(
        rf'(?:a |an )?({TERM}) (?:is defined as|means|is by definition) {ART}({TERM})(?: and {ART}({TERM}))?',
    ):
        return row('definition', *[noun(x) for x in m.groups() if x])
    if m := match(
        rf'(?:something|an object) is {ART}({TERM}) if and only if it is {ART}({TERM})(?: and {ART}({TERM}))?',
    ):
        return row('definition', *[noun(x) for x in m.groups() if x])
    if m := match(rf'(?:every|each|an?) ({TERM}) is (?:a kind of )?{ART}({TERM})'):
        return row('subclass', noun(m[1]), noun(m[2]))
    if m := match(rf'all ({TERM}) are ({TERM})'):
        return row('subclass', noun(m[1], True), noun(m[2], True))
    if m := match(rf'no ({TERM}) (is|are) {ART}({TERM})'):
        return row(
            'exclusion',
            noun(m[1], m[2].lower() == 'are'),
            noun(m[3], m[2].lower() == 'are'),
        )
    if m := match(rf'(?:every |each |an? )?({TERM}) has ({WORD}|[0-9]+) ({WORD})'):
        num = m[2].lower()
        require(num.isdigit() or num in NUMBERS, 'expected a numeric property')
        value = str(int(num) if num.isdigit() else NUMBERS.index(num))
        universal = bool(re.match(r'^(?:every|each|an?) ', s, re.I))
        return row(
            'class_attribute' if universal else 'attribute',
            noun(m[1]) if universal else person(m[1]),
            m[3].lower(),
            value,
        )
    if m := re.fullmatch(rf'({NAME}) ({'|'.join(RELATIONS)}) ({NAME})', s):
        return row('relation', person(m[1]), RELATIONS[m[2]], person(m[3]))
    if m := re.fullmatch(rf'({NAME}) is (not )?{ART}({TERM})', s):
        require(
            not (m[3][0].isupper() and not re.search(r' is (?:not )?an? ', s)),
            'possible identity or classification',
        )
        require(
            ' ' not in m[3] or re.search(r' is (?:not )?an? ', s),
            'unclear predicate',
        )
        return row('negative' if m[2] else 'membership', person(m[1]), noun(m[3]))
    raise ValueError('unsupported wording')


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _analyze(
    path: str | Path,
) -> dict[str, Any]:
    """
    Prepare a review report with source passages and proposals.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.

    Returns
    -------
    dict
        Review document with evidence for each proposal.
    """
    text, source = data_file(path)
    rows = []
    for i, span in enumerate(sentences(text, source['format']), 1):
        require(i <= 3000, 'more than 3000 sentences')
        item = dict(id=f's{i:04}', **span)
        try:
            item.update(extract(item['quote'], item['heading']), decision='include')
        except ValueError as e:
            item.update(decision='hold', reason=str(e))
        rows.append(item)
    require(rows, 'no prose found')
    return dict(format='MODEL-review/1', source=source, sentences=rows)


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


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
        """
        value = json.loads(text)
        require(isinstance(value, str) and value, 'expected quoted text')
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


def select_rows(
    report: dict[str, Any],
    review: dict[str, Any] | None = None,
    strict: bool = False,
) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Separate accepted rows from proposals held for review.

    Parameters
    ----------
    report : dict
        Verification or analysis results.
    review : dict, optional
        Recorded decisions about proposed statements.
    strict : bool, optional
        Whether unresolved review entries prevent acceptance.

    Returns
    -------
    tuple
        Accepted rows and rows held back.

    Raises
    ------
    ValueError
        If the review is incomplete or inconsistent with the report.
    """
    if review is None:
        review = report
    require(
        isinstance(review, dict)
        and review.get('format') == report['format']
        and review.get('source') == report['source'],
        'review belongs to a different file or revision',
    )
    supplied = review.get('sentences')
    if not isinstance(supplied, list) or len(supplied) != len(report['sentences']):
        raise ValueError('review must account for every sentence')
    accepted = []
    held = []
    for orig, item in zip(report['sentences'], supplied, strict=True):
        require(
            isinstance(item, dict)
            and all(item.get(k) == v for k, v in orig.items() if k != 'decision')
            and item.keys() <= orig.keys() | {'replacement'},
            'review mismatch at '
            + orig['id']
            + '. Edit only decision and replacement.',
        )
        decision = item.get('decision')
        require(
            decision in ('hold', 'exclude', 'include', 'replace'),
            'invalid review decision',
        )
        require(
            ('replacement' in item) == (decision == 'replace'),
            'replacement requires decision replace',
        )
        if decision == 'hold':
            held.append(orig['id'])
        elif decision == 'include':
            require(
                orig['decision'] == 'include',
                'unresolved sentence ' + orig['id'] + ' needs a replacement',
            )
            accepted.append(orig.copy())
        elif decision == 'replace':
            text = item['replacement']
            require(isinstance(text, str) and text.strip(), 'missing replacement')
            accepted.append({**orig, **extract(text), 'replacement': text})
    require(not strict or not held, 'unresolved sentences: ' + ', '.join(held))
    require(accepted, 'no accepted statements')
    return accepted, held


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


def build_document(
    path: str | Path,
    name: str = 'Document',
    *,
    review: dict[str, object] | None = None,
    strict: bool = False,
) -> dict[str, object]:
    """
    Build an ontology from reviewed document sentences.

    Parameters
    ----------
    path : str or Path
        Original document file.
    name : str, optional
        Identifier for the generated ontology.
    review : dict, optional
        Decisions tied to this revision of the source.
    strict : bool, optional
        Reject sentences still held for review.

    Returns
    -------
    dict[str, object]
        Generated MODEL, included sentence IDs, and held sentences.

    Raises
    ------
    ValueError
        If the decisions do not match the document or policy.
    """
    from .validation import checked

    report = _analyze(path)
    rows, held = select_rows(report, review, strict)
    model = render(name, report['source'], rows)
    checked(model, None)
    return dict(model=model, included=[r['id'] for r in rows], held=held)


def trace_document(
    source: str,
    original: str | Path | None = None,
) -> dict[str, object]:
    """
    Read citation provenance and optionally verify quotations.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    original : str or Path, optional
        Document against which to verify the digest and quotations.

    Returns
    -------
    dict[str, object]
        Citation records attached to the active namespace.

    Raises
    ------
    ValueError
        If citations are absent or the source differs.
    """
    from .validation import checked

    _, facts, _, _ = checked(source, None)
    schema = getattr(facts, 'schema', {})
    data = schema.get('citations', {}).get(schema.get('namespace'))
    require(data, 'no document citations')
    if original:
        text, meta = data_file(original)
        require(
            data['source'] == 'urn:sha256:' + meta['sha256'],
            'document digest differs',
        )
        spans = {
            f's{i:04}': s for i, s in enumerate(sentences(text, meta['format']), 1)
        }
        replay = []
        for key, item in data['passages'].items():
            require(
                text[item['start'] : item['end']] == item['quote'],
                'quotation differs for ' + key,
            )
            require(
                key in spans
                and all(item.get(k, '') == v for k, v in spans[key].items()),
                'source location differs for ' + key,
            )
            claim = (
                extract(item['replacement'])
                if 'replacement' in item
                else extract(item['quote'], spans[key]['heading'])
            )
            replay.append({'id': key, **spans[key], **claim})
        expected = citations(render(schema['namespace'], meta, replay))
        for key, item in data['passages'].items():
            require(
                item['target'] == expected['passages'][key]['target'],
                'source target differs for ' + key,
            )
        data = {**data, 'verified': True}
    return data


def review_document(
    path: str | Path,
) -> dict[str, object]:
    """
    Extract candidate claims for human review.

    Parameters
    ----------
    path : str or Path
        Original document file.

    Returns
    -------
    dict[str, object]
        Source metadata, sentence decisions, and preview information.

    Raises
    ------
    ValueError
        If the document format is unsupported.
    """
    from .validation import checked

    report = _analyze(path)
    report['summary'] = dict(Counter(row['decision'] for row in report['sentences']))
    try:
        rows, _ = select_rows(report)
        draft = render('Preview', report['source'], rows)
        checked(draft, None)
        report['proposals'] = {
            key: item['target'] for key, item in citations(draft)['passages'].items()
        }
        report['validation'] = 'consistent'
    except ValueError as exc:
        report['validation'] = 'blocked'
        report['diagnostic'] = str(exc)
    return report


def command(
    argv: list[str],
) -> int:
    """
    Run the document command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    cli = argparse.ArgumentParser(
        prog='model document',
        description=(
            'Offline English document extraction, reproducible '
            'review and source tracing.'
        ),
    )
    modes = cli.add_subparsers(dest='action', required=True)
    for action in ('review', 'build', 'trace'):
        parser = modes.add_parser(action)
        parser.add_argument('file', type=Path)
        parser.add_argument('-o', '--output', type=Path, help='create a new file')
        if action == 'build':
            parser.add_argument(
                '--review',
                type=Path,
                help='apply decisions from a matching review',
            )
            parser.add_argument(
                '--strict',
                action='store_true',
                help='fail if any sentence is still on hold',
            )
            parser.add_argument('--name', default='Document')
        if action == 'trace':
            parser.add_argument(
                '--against',
                type=Path,
                help='verify quotations against original document',
            )
    args = cli.parse_args(argv)
    try:
        if args.action == 'build':
            decisions = (
                json.loads(args.review.read_text(encoding='utf8'))
                if args.review
                else None
            )
            result = build_document(
                args.file,
                args.name,
                review=decisions,
                strict=args.strict,
            )
            out, held = result['model'], result['held']
            assert isinstance(out, str) and isinstance(held, list)
            if held:
                print('Held for review — ' + ', '.join(held), file=sys.stderr)
        else:
            data = (
                review_document(args.file)
                if args.action == 'review'
                else trace_document(args.file.read_text(encoding='utf8'), args.against)
            )
            out = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            with args.output.open('x', encoding='utf8') as f:
                f.write(out)
        else:
            sys.stdout.write(out)
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


# !SECTION
