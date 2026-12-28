"""
:mod:`tests.unit.test_u_presentation` module.

Check proof explanations and terminal search reports.
"""

from collections.abc import Callable
from typing import Self

from modellang_core import presentation

# SECTION: TESTS


class TestProofExplanation:
    """Exercise proof explanation."""

    def test_negative_goal(self: Self) -> None:
        """Keep negation in a formal proof explanation."""
        explain: Callable[[dict[str, object], str, bool], str] = presentation.explain
        goal = ['¬isa', 'Tile', 'Circle']
        claim = {'goal': goal, 'given': [], 'steps': []}
        text = explain({'facts': [goal], 'claims': [claim]}, 'formal', False)
        assert 'Therefore ¬Circle(Tile).' in text

    def test_search_evidence(self: Self) -> None:
        """Remove solver prefixes only from the terminal rendering."""
        claim = 'class:Shape(individual:Tile)'
        step = {'role': 'conclusion', 'claim': claim, 'using': ['given']}
        report = dict(
            status='PROVED',
            kind='goal',
            name='tile',
            method='direct',
            checks=2,
            selected=['given'],
            available=1,
            reason='',
            steps=[step],
        )
        text = presentation.format_search(report)
        assert 'conclusion — Shape(Tile)' in text
        assert 'Using given' in text
        assert step['claim'] == claim


# !SECTION
