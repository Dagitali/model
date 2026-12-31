"""
:mod:`tests.integration.documents.test_i_review` module.

Verify document review behavior across services.
"""

from typing import Self

import pytest

from modellang_core import (
    build_document,
    review_document,
)
from tests.support import checked_field
from tests.support.documents import (
    GEOMETRY,
    DocumentSuite,
)

# SECTION: TESTS


class TestReview(DocumentSuite):
    """Exercise document review behavior."""

    def test_conflict_review(self: Self) -> None:
        """Review contradictory proposals."""
        path = self.source('Alice is a teacher. Alice is not a teacher.')
        review = review_document(path)
        checked_field(review, 'sentences', list)[1]['decision'] = 'exclude'
        assert build_document(path, review=review, strict=True)['included'] == ['s0001']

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

    def test_incomplete_review(self: Self) -> None:
        """Reject omitted decisions before applying the remaining decisions."""
        report = review_document(GEOMETRY)
        checked_field(report, 'sentences', list).pop()
        with pytest.raises(ValueError, match='account for every sentence'):
            build_document(GEOMETRY, review=report)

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
            r = review_document(GEOMETRY)
            checked_field(r, 'sentences', list)[8].update(changes)
            with pytest.raises(ValueError):
                build_document(GEOMETRY, review=r)

    def test_pronouns_and_modality(self: Self) -> None:
        """Check pronouns and modal qualifiers."""
        path = self.source(
            'Alice is a doctor. Bob is a teacher. She is a musician. It is a star. Alice may be a pilot. Bob is either a student or a teacher. Alice is Bob. Alice is a former senator. Alice is working today.',
        )
        assert review_document(path)['summary'] == dict(include=2, hold=7)
        with pytest.raises(ValueError, match='unresolved'):
            build_document(path, strict=True)

    def test_review(self: Self) -> None:
        """Review extracted statements before acceptance."""
        r = review_document(GEOMETRY)
        assert r['summary'] == dict(include=10, hold=2)
        assert r['validation'] == 'consistent'
        proposals = checked_field(r, 'proposals', dict)
        assert 'definitions' in proposals['s0004']
        assert 'rules' in proposals['s0005']
        assert checked_field(r, 'sentences', list)[8]['decision'] == 'hold'

    def test_stale_review(self: Self) -> None:
        """Reject a review of an outdated source."""
        path = self.source('Alice is a teacher.')
        review = review_document(path)
        self.source('Alice is a student.')
        with pytest.raises(ValueError, match='revision'):
            build_document(path, review=review)


# !SECTION
