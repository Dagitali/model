"""
:mod:`tests.unit.test_u_probability_language` module.

Test English rendering of probability events.
"""

from collections.abc import Callable
from typing import Self

from modellang_core import probability_language

# SECTION: TESTS


class TestProbabilityEnglish:
    """Exercise probability expressions in English."""

    def test_event_membership(self: Self) -> None:
        """Render an event predicate with its subject first."""
        say: Callable[[str], str] = probability_language.say
        assert say('Student(Ada)') == 'Ada is a Student'


# !SECTION
