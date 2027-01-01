"""
:mod:`tests.unit.presentation.test_u_search` module.

Check terminal search reports.
"""

from typing import Self

from modellang_core.presentation.search import format_search

# SECTION: TESTS


class TestSearch:
    """Keep solver evidence separate from its display."""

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
        text = format_search(report)
        assert 'conclusion — Shape(Tile)' in text
        assert 'Using given' in text
        assert step['claim'] == claim


# !SECTION
