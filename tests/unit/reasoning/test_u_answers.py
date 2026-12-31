"""
:mod:`tests.unit.reasoning.test_u_answers` module.

Check the boundary between proof requests and projections.
"""

from typing import Self

import pytest

from modellang_core.reasoning.answers import answer

# SECTION: TESTS


class TestAnswers:
    """Validate requests before attempting proofs."""

    def test_answer_rejects_selection(self: Self) -> None:
        """Keep tabular queries out of proof evaluation."""
        with pytest.raises(ValueError, match='expected a proof request'):
            answer(('Tiles', {}, [], []), ('select', (('?x',), ())))


# !SECTION
