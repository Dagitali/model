"""
:mod:`tests.integration.test_i_document` module.

Test document extraction, review, and source tracing.

Notes
-----
Keep hypotheses separate from accepted premises during review.
"""

import json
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
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import invoke
from tests.support.headers import compatibility_header
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


D = EXAMPLES / 'documents'
G = D / 'geometry.md'
S = D / 'school.txt'


# !SECTION


# SECTION: FUNCTIONS


def model_source(
    path: Path,
    name: str = 'Document',
) -> str:
    """
    Extract the generated MODEL text from a successful document build.

    Parameters
    ----------
    path : Path
        Original document.
    name : str, optional
        Ontology name used for qualified symbols.

    Returns
    -------
    str
        Source ready for parsing or proof tracing.
    """
    return checked_field(build_document(path, name), 'model', str)


# !SECTION


# SECTION: TESTS


class TestDocuments(WorkspaceSuite):
    """Exercise document extraction, review, and source tracing."""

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
        p.write_text(s, encoding='utf-8')
        return p

    def test_bad_documents(self: Self) -> None:
        """Reject malformed documents."""
        for filename in ('bad.docx', 'binary.pdf', 'empty.txt'):
            with pytest.raises(ValueError):
                review_document(self.source('', filename))

    def test_changed_target(self: Self) -> None:
        """Detect changes to a review target."""
        path = self.source('Alice is a teacher. Alice is a scholar.')
        model = model_source(path)
        with pytest.raises(ValueError, match='provenance'):
            parse(model.replace('- Alice is_a Teacher', '- Alice is_a Scholar'))
        target = 'target: facts / Alice is_a '
        with pytest.raises(ValueError, match='target'):
            parse(model.replace(target + 'Teacher', target + 'Robot'))
        with pytest.raises(ValueError, match='target'):
            trace_document(model.replace(target + 'Teacher', target + 'Scholar'), path)

    def test_cli(self: Self) -> None:
        """Keep strict failures and repeated exports from modifying files."""
        out = self.root / 'example.model'
        args = ('document', 'build', G, '-o', out)
        code, output, error = invoke(*args, '--strict')
        assert (code, output) == (1, '')
        assert 'unresolved sentences: s0009, s0010' in error
        assert not out.exists()
        code, output, warning = invoke(*args)
        assert (code, output) == (0, '')
        assert 'Held for review' in warning
        original = out.read_bytes()
        code, output, error = invoke(*args)
        assert (code, output) == (1, '')
        assert out.name in error
        assert out.read_bytes() == original

    def test_cli_review_and_trace(self: Self) -> None:
        """Verify the reviewed CLI export against its original document."""
        code, report, error = invoke('document', 'review', G)
        assert (code, error) == (0, '')
        assert json.loads(report) == review_document(G)
        out = self.root / 'reviewed.model'
        assert invoke(
            'document',
            'build',
            G,
            '--review',
            D / 'geometry.decisions.json',
            '--strict',
            '-o',
            out,
        ) == (0, '', '')
        code, trace, error = invoke('document', 'trace', out, '--against', G)
        assert (code, error) == (0, '')
        assert json.loads(trace) == {
            **trace_document(out.read_text(encoding='utf8')),
            'verified': True,
        }

    def test_conflict_review(self: Self) -> None:
        """Review contradictory proposals."""
        path = self.source('Alice is a teacher. Alice is not a teacher.')
        review = review_document(path)
        checked_field(review, 'sentences', list)[1]['decision'] = 'exclude'
        assert build_document(path, review=review, strict=True)['included'] == ['s0001']

    @pytest.mark.parametrize(
        ('claim', 'statement'),
        [
            (
                'If someone is a researcher, then they are a scholar.',
                '∀ ?x. Researcher(?x) ⇒ Scholar(?x)',
            ),
            ('Bob teaches Alice.', 'teaches(Bob, Alice)'),
            ('Club has twelve members.', 'members(Club, 12)'),
        ],
    )
    def test_conjecture_targets(
        self: Self,
        claim: str,
        statement: str,
    ) -> None:
        """
        Trace a proposed statement without asserting facts about its terms.

        Parameters
        ----------
        claim : str
            Controlled prose under review.
        statement : str
            Expected conjecture in the generated ontology.
        """
        path = self.source(f'Conjecture: {claim}')
        model = model_source(path)
        assert 'facts:' not in model
        passages = checked_field(trace_document(model, path), 'passages', dict)
        assert passages['s0001']['target'] == f'conjectures / s0001: {statement}'

    def test_conjectures(self: Self) -> None:
        """Keep conjectures separate from accepted facts."""
        model = model_source(G)
        rows = discover(model, prove=True)
        assert [r['status'] for r in rows] == ['PROVED', 'PROVED']
        _, f, r, _ = parse(model)
        assert ('isa', 'Document.Panel', 'Document.Square') not in close(f, r)[0]

    def test_correction(self: Self) -> None:
        """Apply a reviewed correction."""
        review = json.loads((D / 'geometry.decisions.json').read_text(encoding='utf-8'))
        result = build_document(G, review=review, strict=True)
        trace = trace_document(checked_field(result, 'model', str), G)
        row = checked_field(trace, 'passages', dict)['s0009']
        assert row['quote'] == 'It is a square.'
        assert row['replacement'] == 'Panel is a square.'
        assert result['held'] == []

    def test_db_versions(self: Self) -> None:
        """Track document revisions in storage."""
        with Database(':memory:') as db:
            for f in ('geometry.model', 'geometry-reviewed.model'):
                db.load((D / f).read_text(encoding='utf-8'))
            assert 's0009' not in checked_field(
                db.citations('Geometry', at=1),
                'passages',
                dict,
            )
            assert 's0009' in checked_field(db.citations('Geometry'), 'passages', dict)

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

    def test_duplicates(self: Self) -> None:
        """Handle repeated source passages."""
        path = self.source('Alice is a teacher. Alice is a teacher.')
        model = model_source(path)
        assert len(parse(model)[1]) == 1
        assert len(checked_field(trace_document(model, path), 'passages', dict)) == 2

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

    def test_incomplete_review(self: Self) -> None:
        """Reject omitted decisions before applying the remaining decisions."""
        report = review_document(G)
        checked_field(report, 'sentences', list).pop()
        with pytest.raises(ValueError, match='account for every sentence'):
            build_document(G, review=report)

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

    def test_markdown_unclosed_fence(self: Self) -> None:
        """Reject a closing fence shorter than its opener."""
        path = self.source('~~~~\nAlice is a teacher.\n~~~', 'notes.md')
        with pytest.raises(ValueError, match='unterminated Markdown code block'):
            review_document(path)

    def test_named_relations(self: Self) -> None:
        """Extract named relationships."""
        model = model_source(S, 'School')
        _, facts, rules, _ = parse(model)
        assert ('School.teaches', 'School.Bob', 'School.Alice') in facts
        assert ('School.members', 'School.Club', '12') in facts
        assert ('isa', 'School.AdaLovelace', 'School.Scholar') in close(facts, rules)[0]

    def test_negation(self: Self) -> None:
        """Preserve explicit negation."""
        p = self.source('Alice is not a robot. Conjecture: Alice is a robot.')
        assert discover(model_source(p), prove=True)[0]['status'] == 'REFUTED'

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
            checked_field(r, 'sentences', list)[8].update(changes)
            with pytest.raises(ValueError):
                build_document(G, review=r)

    def test_plural(self: Self) -> None:
        """Resolve plural references."""
        path = self.source('All rhombuses are quadrilaterals. All people are mammals.')
        model = model_source(path)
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

    def test_proof_sources(self: Self) -> None:
        """Trace proofs to their source passages."""
        with Database(':memory:') as db:
            db.load(model_source(G, 'Geometry'))
            proof = db.why('Geometry', 'Tile has_a sides 4')
            quotes = []
            for step in proof:
                citations = checked_field(step, 'citations', dict)
                passages = citations['Geometry']['passages']
                quotes.append(next(iter(passages.values()))['quote'])
            assert quotes == [
                'Tile is a rectangle.',
                'Every rectangle is a quadrilateral.',
                'Every quadrilateral has four sides.',
            ]

    def test_review(self: Self) -> None:
        """Review extracted statements before acceptance."""
        r = review_document(G)
        assert r['summary'] == dict(include=10, hold=2)
        assert r['validation'] == 'consistent'
        proposals = checked_field(r, 'proposals', dict)
        assert 'definitions' in proposals['s0004']
        assert 'rules' in proposals['s0005']
        assert checked_field(r, 'sentences', list)[8]['decision'] == 'hold'

    def test_source_hash(self: Self) -> None:
        """Check the source digest."""
        path = self.source('Alice is a teacher.')
        model = model_source(path)
        self.source('Alice is a teacher.\n')
        with pytest.raises(ValueError, match='digest'):
            trace_document(model, path)

    def test_stale_review(self: Self) -> None:
        """Reject a review of an outdated source."""
        path = self.source('Alice is a teacher.')
        review = review_document(path)
        self.source('Alice is a student.')
        with pytest.raises(ValueError, match='revision'):
            build_document(path, review=review)

    def test_version_gate(self: Self) -> None:
        """Enforce source version requirements."""
        model = model_source(G)
        with pytest.raises(ValueError):
            parse(model.replace('version: 1', compatibility_header(25)))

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


# !SECTION
