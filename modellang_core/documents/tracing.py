"""
:mod:`modellang_core.documents.tracing` module.

Verify citation targets, quotations, and locations against original documents.
"""

from __future__ import annotations

from pathlib import Path

from ..kernel import require
from .citation import citations, render
from .extraction import data_file, extract, sentences

# SECTION: FUNCTIONS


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
    from ..language.validation import checked

    _, facts, _, _ = checked(source, None)
    schema = getattr(facts, 'schema', {})
    data = schema.get('citations', {}).get(schema.get('namespace'))
    if not isinstance(data, dict) or not data:
        raise ValueError('no document citations')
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


# !SECTION
