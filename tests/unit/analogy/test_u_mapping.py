"""
:mod:`tests.unit.analogy.test_u_mapping` module.

Check structural substitutions.
"""

from typing import Self

from modellang_core.analogy.mapping import replace, symbols

# SECTION: TESTS


class TestMapping:
    """Check structural substitutions."""

    def test_nested_terms(self: Self) -> None:
        """Preserve repeated symbols and cardinality bounds."""
        term = ('edge', ('A', 'A'), 1, None)
        assert list(symbols(term)) == ['edge', 'A', 'A']
        assert replace(term, {'A': 'B'}) == ('edge', ('B', 'B'), 1, None)


# !SECTION
