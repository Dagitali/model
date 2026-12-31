"""
:mod:`tests.unit.analogy.test_u_suggestion` module.

Check candidate ranking.
"""

from typing import Self

from modellang_core.analogy.suggestion import profiles
from modellang_core.analogy.theory import Theory
from tests.support.analogy import ECOLOGY

# SECTION: TESTS


class TestSuggestion:
    """Check candidate ranking."""

    def test_direction(self: Self) -> None:
        """Distinguish argument positions in relation features."""
        counts, dependencies = profiles(Theory(ECOLOGY))
        edge = ('fact', 'Ecology.grows_in', 'Ecology.Oak', 'Ecology.Meadow')
        assert dependencies[edge] == set(edge[1:])
        assert counts['Ecology.Oak']['fact', 'relation', 'here', 'individual'] == 1
        assert counts['Ecology.Meadow']['fact', 'relation', 'individual', 'here'] == 1


# !SECTION
