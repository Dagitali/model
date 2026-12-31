"""
:mod:`modellang_core.documents.review` module.

Apply review decisions and validate the resulting ontology.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from ..kernel import require
from .citation import citations, render
from .extraction import data_file, extract, sentences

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


# SECTION: FUNCTIONS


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
    from ..language.validation import checked

    report = _analyze(path)
    rows, held = select_rows(report, review, strict)
    model = render(name, report['source'], rows)
    checked(model, None)
    return dict(model=model, included=[r['id'] for r in rows], held=held)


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
    from ..language.validation import checked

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


# !SECTION
