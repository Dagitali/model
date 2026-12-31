"""
:mod:`tests.unit.documents.test_u_review` module.

Check sentence selection independently of file parsing.
"""

from typing import Self

import pytest

from modellang_core.documents.review import select_rows

# SECTION: TESTS


class TestReview:
    """Check sentence selection independently of file parsing."""

    def test_held(self: Self) -> None:
        """Keep held sentences out of builds and reject them in strict mode."""
        row = {'id': 's0001', 'decision': 'include'}
        report = {
            'format': 'MODEL-review/1',
            'source': {},
            'sentences': [row, {'id': 's0002', 'decision': 'hold'}],
        }
        assert select_rows(report) == ([row], ['s0002'])
        with pytest.raises(ValueError, match='unresolved sentences: s0002'):
            select_rows(report, strict=True)


# !SECTION
