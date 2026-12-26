"""
:mod:`tests.unit.math.test_u_category` module.

Test composition tables for finite categories.
"""

from typing import Self

from modellang_core.math.category import check_table

# SECTION: TESTS


class TestCategoryComposition:
    """Exercise category composition."""

    def test_empty_table(self: Self) -> None:
        """Accept the empty category without inventing arrows."""
        category = check_table({}, {}, {})  # type: ignore[no-untyped-call]
        assert not category.table
        assert category.triples == 0


# !SECTION
