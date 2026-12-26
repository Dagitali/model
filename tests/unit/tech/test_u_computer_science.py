"""
:mod:`tests.unit.tech.test_u_computer_science` module.

Test search results and probe traces for empty arrays.
"""

from typing import Self

from modellang_core.tech.computer_science import search

# SECTION: TESTS


class TestBinarySearch:
    """Exercise binary search."""

    def test_empty_array(self: Self) -> None:
        """Return no index or probe for an empty array."""
        run = search(
            [],
            4,
            'BinarySearch',
            'Empty',
        )
        assert run.result is None
        assert not run.steps


# !SECTION
