"""
:mod:`tests.test_document` module.

Test document extraction, review and source tracing.

Notes
-----
Keep hypotheses separate from accepted premises during review.
"""

import io
import json
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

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


D = Path(__file__).resolve().parents[1] / 'examples' / 'documents'
G = D / 'geometry.md'
S = D / 'school.txt'


# !SECTION


# SECTION: TESTS


class Documents(unittest.TestCase):
    """Exercise document extraction, review and source tracing."""

    def setUp(self):
        """Create an isolated document workspace."""
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def source(self, s, filename='test.txt'):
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

    def test_review(self):
        """Review extracted statements before acceptance."""
        r = review_document(G)
        self.assertEqual(r['summary'], dict(include=10, hold=2))
        self.assertEqual(r['validation'], 'consistent')
        self.assertIn('definitions', r['proposals']['s0004'])
        self.assertIn('rules', r['proposals']['s0005'])
        self.assertEqual(r['sentences'][8]['decision'], 'hold')

    def test_conjectures(self):
        """Keep conjectures separate from accepted facts."""
        model = build_document(G)['model']
        rows = discover(model, prove=True)
        self.assertEqual([r['status'] for r in rows], ['PROVED', 'PROVED'])
        _, f, r, _ = parse(model)
        self.assertNotIn(('isa', 'Document.Panel', 'Document.Square'), close(f, r)[0])

    def test_hypothesis_not_assumed(self):
        """Exclude hypotheses from the premises."""
        path = self.source('# Conjectures\nAlice is a student.', 'claims.md')
        model = build_document(path)['model']
        self.assertFalse(parse(model)[1])
        self.assertEqual(discover(model, prove=True)[0]['status'], 'UNKNOWN')
        self.assertTrue(trace_document(model, path)['verified'])

    def test_named_relations(self):
        """Extract named relationships."""
        model = build_document(S, 'School')['model']
        _, facts, rules, _ = parse(model)
        self.assertIn(('School.teaches', 'School.Bob', 'School.Alice'), facts)
        self.assertIn(('School.members', 'School.Club', '12'), facts)
        self.assertIn(
            ('isa', 'School.AdaLovelace', 'School.Scholar'),
            close(facts, rules)[0],
        )

    def test_plural(self):
        """Resolve plural references."""
        model = build_document(
            self.source('All rhombuses are quadrilaterals. All people are mammals.'),
        )['model']
        self.assertIn('Rhombus: [Quadrilateral]', model)
        self.assertIn('Person: [Mammal]', model)

    def test_pronouns_and_modality(self):
        """Check pronouns and modal qualifiers."""
        path = self.source(
            'Alice is a doctor. Bob is a teacher. She is a musician. It is a star. Alice may be a pilot. Bob is either a student or a teacher. Alice is Bob. Alice is a former senator. Alice is working today.',
        )
        self.assertEqual(review_document(path)['summary'], dict(include=2, hold=7))
        with self.assertRaisesRegex(ValueError, 'unresolved'):
            build_document(path, strict=True)

    def test_negation(self):
        """Preserve explicit negation."""
        p = self.source('Alice is not a robot. Conjecture: Alice is a robot.')
        self.assertEqual(
            discover(build_document(p)['model'], prove=True)[0]['status'],
            'REFUTED',
        )

    def test_conflicts(self):
        """Identify conflicting extractions."""
        for src in (
            'Alice is a person. No person is a robot. Alice is a robot.',
            'Bob has two cars. Bob has three cars.',
            'Alice is a teacher. Alice is not a teacher.',
            'A bird is defined as an animal. An animal is defined as a bird.',
        ):
            with self.subTest(src=src):
                p = self.source(src)
                self.assertEqual(review_document(p)['validation'], 'blocked')
                with self.assertRaises(ValueError):
                    build_document(p)

    def test_conflict_review(self):
        """Review contradictory proposals."""
        path = self.source('Alice is a teacher. Alice is not a teacher.')
        review = review_document(path)
        review['sentences'][1]['decision'] = 'exclude'
        self.assertEqual(
            build_document(path, review=review, strict=True)['included'],
            ['s0001'],
        )

    def test_duplicates(self):
        """Handle repeated source passages."""
        path = self.source('Alice is a teacher. Alice is a teacher.')
        model = build_document(path)['model']
        self.assertEqual(len(parse(model)[1]), 1)
        self.assertEqual(len(trace_document(model, path)['passages']), 2)

    def test_correction(self):
        """Apply a reviewed correction."""
        review = json.loads((D / 'geometry.decisions.json').read_text())
        result = build_document(G, review=review, strict=True)
        row = trace_document(result['model'], G)['passages']['s0009']
        self.assertEqual(row['quote'], 'It is a square.')
        self.assertEqual(row['replacement'], 'Panel is a square.')
        self.assertEqual(result['held'], [])

    def test_stale_review(self):
        """Reject a review of an outdated source."""
        path = self.source('Alice is a teacher.')
        review = review_document(path)
        self.source('Alice is a student.')
        with self.assertRaisesRegex(ValueError, 'revision'):
            build_document(path, review=review)

    def test_no_review_injection(self):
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
            with self.assertRaises(ValueError):
                build_document(G, review=r)

    def test_changed_target(self):
        """Detect changes to a review target."""
        path = self.source('Alice is a teacher. Alice is a scholar.')
        model = build_document(path)['model']
        with self.assertRaisesRegex(ValueError, 'provenance'):
            parse(model.replace('- Alice is_a Teacher', '- Alice is_a Scholar'))
        with self.assertRaisesRegex(ValueError, 'target'):
            parse(
                model.replace(
                    'target: facts / Alice is_a Teacher',
                    'target: facts / Alice is_a Robot',
                ),
            )
        with self.assertRaisesRegex(ValueError, 'target'):
            trace_document(
                model.replace(
                    'target: facts / Alice is_a Teacher',
                    'target: facts / Alice is_a Scholar',
                ),
                path,
            )

    def test_source_hash(self):
        """Check the source digest."""
        path = self.source('Alice is a teacher.')
        model = build_document(path)['model']
        self.source('Alice is a teacher.\n')
        with self.assertRaisesRegex(ValueError, 'digest'):
            trace_document(model, path)

    def test_markdown(self):
        """Preserve Markdown passage context."""
        p = self.source(
            '# Text #1\n\n- Alice is a teacher\n- Bob is a student\n\n```text\nAlice is a robot.\n```\n> Bob is a robot. Alice is a fish.\n',
            'notes.md',
        )
        r = build_document(p)
        self.assertEqual(len(r['included']), 2)
        self.assertEqual(
            trace_document(r['model'], p)['passages']['s0001']['heading'],
            'Text #1',
        )

    def test_docx(self):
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
        self.assertEqual(
            (row['quote'], row['paragraph'], row['heading']),
            ('Alice is a teacher.', 2, 'People'),
        )

    def test_bad_documents(self):
        """Reject malformed documents."""
        for filename in ('bad.docx', 'binary.pdf', 'empty.txt'):
            with self.assertRaises(ValueError):
                review_document(self.source('', filename))

    def test_proof_sources(self):
        """Trace proofs to their source passages."""
        with Database(':memory:') as db:
            db.load(build_document(G, 'Geometry')['model'])
            proof = db.why('Geometry', 'Tile has_a sides 4')
            quotes = [
                next(iter(x['citations']['Geometry']['passages'].values()))['quote']
                for x in proof
            ]
            self.assertEqual(
                quotes,
                [
                    'Tile is a rectangle.',
                    'Every rectangle is a quadrilateral.',
                    'Every quadrilateral has four sides.',
                ],
            )

    def test_db_versions(self):
        """Track document revisions in storage."""
        with Database(':memory:') as db:
            for f in ('geometry.model', 'geometry-reviewed.model'):
                db.load((D / f).read_text())
            self.assertNotIn('s0009', db.citations('Geometry', at=1)['passages'])
            self.assertIn('s0009', db.citations('Geometry')['passages'])

    def test_version_gate(self):
        """Enforce source version requirements."""
        with self.assertRaises(ValueError):
            parse(
                build_document(G)['model'].replace(
                    'version: 1',
                    compatibility_header(25),
                ),
            )

    def test_cli(self):
        """Run document review commands."""
        out = self.root / 'example.model'
        args = ['build', str(G), '-o', str(out)]
        with redirect_stderr(io.StringIO()):
            self.assertEqual(command(args + ['--strict']), 1)
            self.assertFalse(out.exists())
            self.assertEqual(command(args), 0)
            self.assertEqual(command(args), 1)


# !SECTION
