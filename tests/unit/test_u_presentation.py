"""
:mod:`tests.unit.test_u_presentation` module.

Test negation in formal proof explanations.
"""

from typing import Self

from modellang_core.presentation import explain

# SECTION: TESTS


class TestProofExplanation:
    """Exercise proof explanation."""

    def test_negative_goal(self: Self) -> None:
        """Keep negation in a formal proof explanation."""
        goal = ['¬isa', 'Tile', 'Circle']
        claim = {'goal': goal, 'given': [], 'steps': []}
        text = explain({'facts': [goal], 'claims': [claim]}, 'formal', False)
        assert 'Therefore ¬Circle(Tile).' in text


# !SECTION
