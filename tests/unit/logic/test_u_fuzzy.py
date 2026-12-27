"""
:mod:`tests.unit.logic.test_u_fuzzy` module.

Test bounds on fuzzy membership grades.
"""

from collections.abc import Callable
from fractions import Fraction
from typing import Self

import pytest

from modellang_core.logic import fuzzy

# SECTION: TESTS


class TestFuzzyGrades:
    """Exercise fuzzy grades."""

    def test_outside_unit_interval(self: Self) -> None:
        """Reject membership grades below zero or greater than one."""
        grade: Callable[[str], Fraction] = fuzzy.grade
        for value in ('-1/2', '3/2'):
            with pytest.raises(ValueError, match='membership degree must be'):
                grade(value)


# !SECTION
