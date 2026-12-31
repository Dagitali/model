"""
:mod:`tests.integration.documents.test_i_extraction` module.

Verify document extraction behavior across services.
"""

from typing import Self
from zipfile import ZipFile

import pytest

from modellang_core import (
    close,
    discover,
    parse,
    review_document,
    trace_document,
)
from tests.support import checked_field
from tests.support.documents import (
    GEOMETRY,
    SCHOOL,
    DocumentSuite,
    model_source,
)

# SECTION: TESTS


class TestExtraction(DocumentSuite):
    """Exercise document extraction behavior."""

    def test_bad_documents(self: Self) -> None:
        """Reject malformed documents."""
        for filename in ('bad.docx', 'binary.pdf', 'empty.txt'):
            with pytest.raises(ValueError):
                review_document(self.source('', filename))

    def test_conjectures(self: Self) -> None:
        """Keep conjectures separate from accepted facts."""
        model = model_source(GEOMETRY)
        rows = discover(model, prove=True)
        assert [r['status'] for r in rows] == ['PROVED', 'PROVED']
        _, f, r, _ = parse(model)
        assert ('isa', 'Document.Panel', 'Document.Square') not in close(f, r)[0]

    def test_docx(self: Self) -> None:
        """Read Word document paragraphs."""
        p = self.root / 'word.docx'
        with ZipFile(p, 'w') as z:
            z.writestr(
                'word/document.xml',
                """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>People</w:t></w:r></w:p>
<w:p><w:r><w:t>Alice is a </w:t></w:r><w:r><w:t>teacher.</w:t></w:r></w:p></w:body></w:document>""",
            )
        trace = trace_document(model_source(p), p)
        row = checked_field(trace, 'passages', dict)['s0001']
        assert (row['quote'], row['paragraph'], row['heading']) == (
            'Alice is a teacher.',
            2,
            'People',
        )

    def test_docx_missing_body(self: Self) -> None:
        """Reject a Word package without the main document body."""
        path = self.root / 'empty.docx'
        with ZipFile(path, 'w') as archive:
            archive.writestr('word/document.xml', '<document/>')
        with pytest.raises(ValueError, match='missing document body'):
            review_document(path)

    def test_hypothesis_not_assumed(self: Self) -> None:
        """Exclude hypotheses from the premises."""
        path = self.source('# Conjectures\nAlice is a student.', 'claims.md')
        model = model_source(path)
        assert not parse(model)[1]
        assert discover(model, prove=True)[0]['status'] == 'UNKNOWN'
        assert trace_document(model, path)['verified']

    def test_if_and_only_if(self: Self) -> None:
        """Preserve both conditions of a biconditional definition."""
        path = self.source(
            'Something is a square if and only if it is a rectangle and a rhombus.',
        )
        assert 'Square(?x): Rectangle(?x) ∧ Rhombus(?x)' in model_source(path)

    def test_markdown_unclosed_fence(self: Self) -> None:
        """Reject a closing fence shorter than its opener."""
        path = self.source('~~~~\nAlice is a teacher.\n~~~', 'notes.md')
        with pytest.raises(ValueError, match='unterminated Markdown code block'):
            review_document(path)

    def test_named_relations(self: Self) -> None:
        """Extract named relationships."""
        model = model_source(SCHOOL, 'School')
        _, facts, rules, _ = parse(model)
        assert ('School.teaches', 'School.Bob', 'School.Alice') in facts
        assert ('School.members', 'School.Club', '12') in facts
        assert ('isa', 'School.AdaLovelace', 'School.Scholar') in close(facts, rules)[0]

    def test_negation(self: Self) -> None:
        """Preserve explicit negation."""
        p = self.source('Alice is not a robot. Conjecture: Alice is a robot.')
        assert discover(model_source(p), prove=True)[0]['status'] == 'REFUTED'

    def test_plural(self: Self) -> None:
        """Resolve plural references."""
        path = self.source('All rhombuses are quadrilaterals. All people are mammals.')
        model = model_source(path)
        assert 'Rhombus: [Quadrilateral]' in model
        assert 'Person: [Mammal]' in model


# !SECTION
