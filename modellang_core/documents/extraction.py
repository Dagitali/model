"""
:mod:`modellang_core.documents.extraction` module.

Decode documents and extract candidate statements with their source spans.
"""

from __future__ import annotations

import hashlib
import io
import re
from collections.abc import Iterator
from functools import partial
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from ..kernel import require
from ..natural_language.passages import concept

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


# SECTION: FUNCTIONS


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


# !SECTION
