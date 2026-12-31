"""
:mod:`tests.integration.documents.test_i_citation` module.

Verify document citation behavior across services.
"""

from typing import Self

import pytest

from modellang_core import (
    Database,
    parse,
    trace_document,
)
from tests.support import checked_field
from tests.support.documents import DOCUMENTS, GEOMETRY, DocumentSuite, model_source
from tests.support.headers import compatibility_header

# SECTION: TESTS


class TestCitation(DocumentSuite):
    """Exercise document citation behavior."""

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

    def test_db_versions(self: Self) -> None:
        """Track document revisions in storage."""
        with Database(':memory:') as db:
            for f in ('geometry.model', 'geometry-reviewed.model'):
                db.load((DOCUMENTS / f).read_text(encoding='utf-8'))
            assert 's0009' not in checked_field(
                db.citations('Geometry', at=1),
                'passages',
                dict,
            )
            assert 's0009' in checked_field(db.citations('Geometry'), 'passages', dict)

    def test_duplicates(self: Self) -> None:
        """Handle repeated source passages."""
        path = self.source('Alice is a teacher. Alice is a teacher.')
        model = model_source(path)
        assert len(parse(model)[1]) == 1
        assert len(checked_field(trace_document(model, path), 'passages', dict)) == 2

    def test_proof_sources(self: Self) -> None:
        """Trace proofs to their source passages."""
        with Database(':memory:') as db:
            db.load(model_source(GEOMETRY, 'Geometry'))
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

    def test_version_gate(self: Self) -> None:
        """Enforce source version requirements."""
        model = model_source(GEOMETRY)
        with pytest.raises(ValueError):
            parse(model.replace('version: 1', compatibility_header(25)))


# !SECTION
