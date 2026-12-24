"""
:mod:`tests.unit.test_u_probability_language` module.

Test English rendering of probability events.
"""

from typing import Self

from modellang_core.probability_language import say

# SECTION: TESTS


class TestProbabilityEnglish:
    """Exercise probability expressions in English."""

    def test_event_membership(self: Self) -> None:
        """Render an event predicate with its subject first."""
        assert say('Student(Ada)') == 'Ada is a Student'


# !SECTION
