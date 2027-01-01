"""
:mod:`tests.unit.presentation.test_u_explanations` module.

Check formal text and LaTeX explanations.
"""

from typing import Self

from modellang_core.presentation.explanations import explain

# SECTION: TESTS


class TestExplanations:
    """Exercise proof explanations."""

    def test_negative_goal(self: Self) -> None:
        """Keep negation and step order in both explanation formats."""
        goal = ['¬isa', 'Tile', 'Circle']
        claim = {'goal': goal, 'given': [], 'steps': []}
        proof = {'facts': [goal], 'claims': [claim]}
        assert explain(proof, 'formal', False) == (
            'Goal — ¬Circle(Tile)\n1. Given ¬Circle(Tile).\nTherefore ¬Circle(Tile).'
        )
        assert explain(proof, 'formal', True) == (
            '\\documentclass{article}\n\\begin{document}\n\\section*{MODEL proof}\n\n'
            'Goal --- ¬Circle(Tile)\n\n1. Given ¬Circle(Tile).\n\n'
            'Therefore ¬Circle(Tile).\n\\end{document}'
        )


# !SECTION
