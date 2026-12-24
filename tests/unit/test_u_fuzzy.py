"""
:mod:`tests.unit.test_u_fuzzy` module.

Test bounds on fuzzy membership grades.
"""

from typing import Self

import pytest

from modellang_core.fuzzy import grade

# SECTION: TESTS


class TestFuzzyGrades:
    """Exercise fuzzy grades."""

    def test_outside_unit_interval(self: Self) -> None:
        """Reject membership grades greater than one."""
        with pytest.raises(ValueError):
            grade('3/2')


# !SECTION
