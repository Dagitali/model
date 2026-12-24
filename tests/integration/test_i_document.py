"""
:mod:`tests.integration.test_i_document` module.

Test document extraction, review and source tracing.

Notes
-----
Keep hypotheses separate from accepted premises during review.
"""

import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from typing import Self
from zipfile import ZipFile

import pytest

from modellang_core import (
    Database,
    build_document,
    close,
    discover,
    parse,
    review_document,
    trace_document,
)
from modellang_core.document import command
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples' / 'documents'
G = D / 'geometry.md'
S = D / 'school.txt'


# !SECTION


# SECTION: TESTS


class TestDocuments:
    """Exercise document extraction, review and source tracing."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Create an isolated document workspace.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.root = tmp_path

    def source(
        self: Self,
        s: str,
        filename: str = 'test.txt',
    ) -> Path:
        """
        Write a document fixture for extraction.

        Parameters
        ----------
        s : str
            Source text to interpret.
        filename : str, optional
            Name of the temporary input file.

        Returns
        -------
        Path
            Path to the temporary document.
        """
        p = self.root / filename
        p.write_text(s, encoding='utf8')
        return p

    def test_review(self: Self) -> None:
        """Review extracted statements before acceptance."""
        r = review_document(G)
        assert r['summary'] == dict(include=10, hold=2)
        assert r['validation'] == 'consistent'
        assert 'definitions' in r['proposals']['s0004']
        assert 'rules' in r['proposals']['s0005']
        assert r['sentences'][8]['decision'] == 'hold'

    def test_conjectures(self: Self) -> None:
        """Keep conjectures separate from accepted facts."""
        model = build_document(G)['model']
        rows = discover(model, prove=True)
        assert [r['status'] for r in rows] == ['PROVED', 'PROVED']
        _, f, r, _ = parse(model)
        assert ('isa', 'Document.Panel', 'Document.Square') not in close(f, r)[0]

    def test_hypothesis_not_assumed(self: Self) -> None:
        """Exclude hypotheses from the premises."""
        path = self.source('# Conjectures\nAlice is a student.', 'claims.md')
        model = build_document(path)['model']
        assert not parse(model)[1]
        assert discover(model, prove=True)[0]['status'] == 'UNKNOWN'
        assert trace_document(model, path)['verified']

    def test_named_relations(self: Self) -> None:
        """Extract named relationships."""
        model = build_document(S, 'School')['model']
        _, facts, rules, _ = parse(model)
        assert ('School.teaches', 'School.Bob', 'School.Alice') in facts
        assert ('School.members', 'School.Club', '12') in facts
        assert ('isa', 'School.AdaLovelace', 'School.Scholar') in close(facts, rules)[0]

    def test_plural(self: Self) -> None:
        """Resolve plural references."""
        model = build_document(
            self.source('All rhombuses are quadrilaterals. All people are mammals.'),
        )['model']
        assert 'Rhombus: [Quadrilateral]' in model
        assert 'Person: [Mammal]' in model

    def test_pronouns_and_modality(self: Self) -> None:
        """Check pronouns and modal qualifiers."""
        path = self.source(
            'Alice is a doctor. Bob is a teacher. She is a musician. It is a star. Alice may be a pilot. Bob is either a student or a teacher. Alice is Bob. Alice is a former senator. Alice is working today.',
        )
        assert review_document(path)['summary'] == dict(include=2, hold=7)
        with pytest.raises(ValueError, match='unresolved'):
            build_document(path, strict=True)

    def test_negation(self: Self) -> None:
        """Preserve explicit negation."""
        p = self.source('Alice is not a robot. Conjecture: Alice is a robot.')
        assert (
            discover(build_document(p)['model'], prove=True)[0]['status'] == 'REFUTED'
        )

    @pytest.mark.parametrize(
        'src',
        (
            'Alice is a person. No person is a robot. Alice is a robot.',
            'Bob has two cars. Bob has three cars.',
            'Alice is a teacher. Alice is not a teacher.',
            'A bird is defined as an animal. An animal is defined as a bird.',
        ),
    )
    def test_conflicts(
        self: Self,
        src: str,
    ) -> None:
        """
        Identify conflicting extractions.

        Parameters
        ----------
        src : str
            Input for this case.
        """
        p = self.source(src)
        assert review_document(p)['validation'] == 'blocked'
        with pytest.raises(ValueError):
            build_document(p)

    def test_conflict_review(self: Self) -> None:
        """Review contradictory proposals."""
        path = self.source('Alice is a teacher. Alice is not a teacher.')
        review = review_document(path)
        review['sentences'][1]['decision'] = 'exclude'
        assert build_document(path, review=review, strict=True)['included'] == ['s0001']

    def test_duplicates(self: Self) -> None:
        """Handle repeated source passages."""
        path = self.source('Alice is a teacher. Alice is a teacher.')
        model = build_document(path)['model']
        assert len(parse(model)[1]) == 1
        assert len(trace_document(model, path)['passages']) == 2

    def test_correction(self: Self) -> None:
        """Apply a reviewed correction."""
        review = json.loads((D / 'geometry.decisions.json').read_text())
        result = build_document(G, review=review, strict=True)
        row = trace_document(result['model'], G)['passages']['s0009']
        assert row['quote'] == 'It is a square.'
        assert row['replacement'] == 'Panel is a square.'
        assert result['held'] == []

    def test_stale_review(self: Self) -> None:
        """Reject a review of an outdated source."""
        path = self.source('Alice is a teacher.')
        review = review_document(path)
        self.source('Alice is a student.')
        with pytest.raises(ValueError, match='revision'):
            build_document(path, review=review)

    def test_no_review_injection(self: Self) -> None:
        """Prevent reviews from inserting unrelated statements."""
        for changes in (
            dict(terms=['Other', 'Teacher']),
            dict(decision='include'),
            dict(
                decision='replace',
                replacement='Alice is a teacher.\nfacts:\n  - Bob is_a Doctor',
            ),
        ):
            r = review_document(G)
            r['sentences'][8].update(changes)
            with pytest.raises(ValueError):
                build_document(G, review=r)

    def test_changed_target(self: Self) -> None:
        """Detect changes to a review target."""
        path = self.source('Alice is a teacher. Alice is a scholar.')
        model = build_document(path)['model']
        with pytest.raises(ValueError, match='provenance'):
            parse(model.replace('- Alice is_a Teacher', '- Alice is_a Scholar'))
        with pytest.raises(ValueError, match='target'):
            parse(
                model.replace(
                    'target: facts / Alice is_a Teacher',
                    'target: facts / Alice is_a Robot',
                ),
            )
        with pytest.raises(ValueError, match='target'):
            trace_document(
                model.replace(
                    'target: facts / Alice is_a Teacher',
                    'target: facts / Alice is_a Scholar',
                ),
                path,
            )

    def test_source_hash(self: Self) -> None:
        """Check the source digest."""
        path = self.source('Alice is a teacher.')
        model = build_document(path)['model']
        self.source('Alice is a teacher.\n')
        with pytest.raises(ValueError, match='digest'):
            trace_document(model, path)

    def test_markdown(self: Self) -> None:
        """Preserve Markdown passage context."""
        p = self.source(
            '# Text #1\n\n- Alice is a teacher\n- Bob is a student\n\n```text\nAlice is a robot.\n```\n> Bob is a robot. Alice is a fish.\n',
            'notes.md',
        )
        r = build_document(p)
        assert len(r['included']) == 2
        assert (
            trace_document(r['model'], p)['passages']['s0001']['heading'] == 'Text #1'
        )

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
        row = trace_document(build_document(p)['model'], p)['passages']['s0001']
        assert (row['quote'], row['paragraph'], row['heading']) == (
            'Alice is a teacher.',
            2,
            'People',
        )

    def test_bad_documents(self: Self) -> None:
        """Reject malformed documents."""
        for filename in ('bad.docx', 'binary.pdf', 'empty.txt'):
            with pytest.raises(ValueError):
                review_document(self.source('', filename))

    def test_proof_sources(self: Self) -> None:
        """Trace proofs to their source passages."""
        with Database(':memory:') as db:
            db.load(build_document(G, 'Geometry')['model'])
            proof = db.why('Geometry', 'Tile has_a sides 4')
            quotes = [
                next(iter(x['citations']['Geometry']['passages'].values()))['quote']
                for x in proof
            ]
            assert quotes == [
                'Tile is a rectangle.',
                'Every rectangle is a quadrilateral.',
                'Every quadrilateral has four sides.',
            ]

    def test_db_versions(self: Self) -> None:
        """Track document revisions in storage."""
        with Database(':memory:') as db:
            for f in ('geometry.model', 'geometry-reviewed.model'):
                db.load((D / f).read_text())
            assert 's0009' not in db.citations('Geometry', at=1)['passages']
            assert 's0009' in db.citations('Geometry')['passages']

    def test_version_gate(self: Self) -> None:
        """Enforce source version requirements."""
        with pytest.raises(ValueError):
            parse(
                build_document(G)['model'].replace(
                    'version: 1',
                    compatibility_header(25),
                ),
            )

    def test_cli(self: Self) -> None:
        """Run document review commands."""
        out = self.root / 'example.model'
        args = ['build', str(G), '-o', str(out)]
        with redirect_stderr(io.StringIO()):
            assert command(args + ['--strict']) == 1
            assert not out.exists()
            assert command(args) == 0
            assert command(args) == 1


# !SECTION
