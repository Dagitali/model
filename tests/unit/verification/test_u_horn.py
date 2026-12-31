"""
:mod:`tests.unit.verification.test_u_horn` module.

Check proof verification contracts.
"""

from typing import Self

from modellang_core.verification.horn import completion

# SECTION: TESTS


class TestCompletion:
    """Distinguish an established goal from an unreachable one."""

    def test_given(self: Self) -> None:
        """Existing rows need no extra steps, while absent goals fail."""
        goal = ('isa', 'A', 'Point')
        assert completion([goal], [], goal) == []
        assert completion([], [], goal) is None


# !SECTION
