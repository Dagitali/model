"""
:mod:`tests.unit.natural_language.test_u_probability` module.

Test English rendering of probability events.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.natural_language import probability

# SECTION: TESTS


class TestProbabilityEnglish:
    """Exercise probability expressions in English."""

    def test_event_membership(self: Self) -> None:
        """Render an event predicate with its subject first."""
        say: Callable[[str], str] = probability.say
        assert say('Student(Ada)') == 'Ada is a Student'


# !SECTION
