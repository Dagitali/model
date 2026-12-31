"""
:mod:`tests.integration.documents.test_i_tracing` module.

Verify document tracing behavior across services.
"""

import json
from typing import Self

import pytest

from modellang_core import (
    build_document,
    review_document,
    trace_document,
)
from tests.support import checked_field
from tests.support.documents import (
    DOCUMENTS,
    GEOMETRY,
    DocumentSuite,
    model_source,
)

# SECTION: TESTS


class TestTracing(DocumentSuite):
    """Exercise document tracing behavior."""

    def test_correction(self: Self) -> None:
        """Apply a reviewed correction."""
        review = json.loads(
            (DOCUMENTS / 'geometry.decisions.json').read_text(encoding='utf-8'),
        )
        result = build_document(GEOMETRY, review=review, strict=True)
        trace = trace_document(checked_field(result, 'model', str), GEOMETRY)
        row = checked_field(trace, 'passages', dict)['s0009']
        assert row['quote'] == 'It is a square.'
        assert row['replacement'] == 'Panel is a square.'
        assert result['held'] == []

    def test_markdown(self: Self) -> None:
        """Preserve Markdown passage context."""
        p = self.source(
            '# Text #1\n\n- Alice is a teacher\n- Bob is a student\n\n```text\nAlice is a robot.\n```\n> Bob is a robot. Alice is a fish.\n',
            'notes.md',
        )
        r = build_document(p)
        assert len(checked_field(r, 'included', list)) == 2
        trace = trace_document(checked_field(r, 'model', str), p)
        assert checked_field(trace, 'passages', dict)['s0001']['heading'] == 'Text #1'

    @pytest.mark.parametrize(
        'code',
        [
            '~~~~text\n~~~\nAlice is a teacher.\n~~~\n~~~~',
            '````text\n```\nAlice is a teacher.\n```\n````',
            '~~~\n~~~text\nAlice is a teacher.\n~~~~ ',
            '```\n~~~\nAlice is a teacher.\n   ```',
            '~~~\n    ~~~\nAlice is a teacher.\n~~~',
            '    # Conjectures',
            '  \t# Conjectures',
            '\t```',
        ],
    )
    def test_markdown_code(
        self: Self,
        code: str,
    ) -> None:
        """
        Keep code out of premises and preserve decoded citation offsets.

        Parameters
        ----------
        code : str
            Code block preceding the only claim.
        """
        text = f'# Café\n{code}\nBob is a student.'.replace('\n', '\r\n')
        path = self.root / 'notes.markdown'
        path.write_bytes(text.encode())
        model = model_source(path)
        assert 'Bob is_a Student' in model
        passages = checked_field(trace_document(model, path), 'passages', dict)
        assert list(passages) == ['s0001']
        row = passages['s0001']
        assert (row['heading'], row['quote']) == ('Café', 'Bob is a student.')
        assert (row['start'], row['end']) == (text.index('Bob'), len(text))

    def test_saved_review(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Replay saved decisions and locations without terminal output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured standard output and error streams.
        """
        report = (DOCUMENTS / 'geometry.review.json').read_text(encoding='utf8')
        assert review_document(GEOMETRY) == json.loads(report)
        decisions = (DOCUMENTS / 'geometry.decisions.json').read_text(encoding='utf8')
        built = build_document(GEOMETRY, 'Geometry', review=json.loads(decisions))
        saved = (DOCUMENTS / 'geometry-reviewed.model').read_text(encoding='utf8')
        assert trace_document(
            checked_field(built, 'model', str),
            GEOMETRY,
        ) == trace_document(saved, GEOMETRY)
        assert capsys.readouterr() == ('', '')

    def test_source_hash(self: Self) -> None:
        """Check the source digest."""
        path = self.source('Alice is a teacher.')
        model = model_source(path)
        self.source('Alice is a teacher.\n')
        with pytest.raises(ValueError, match='digest'):
            trace_document(model, path)


# !SECTION
