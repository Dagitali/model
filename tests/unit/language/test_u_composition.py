"""
:mod:`tests.unit.language.test_u_composition` module.

Compose temporary source sections without altering premises.
"""

from typing import Self

from modellang_core.language.composition import merge, temporary

# SECTION: TESTS


class TestComposition:
    """Compose temporary source sections without altering premises."""

    def test_merge(self: Self) -> None:
        """Append a goal to the existing section without replacing facts."""
        source = 'prove:\n  - A is_a X\nfacts:\n  - A is_a X\n'
        assert merge(source, temporary(source, 'prove', 'A is_a Y')) == (
            'prove:\n  - A is_a X\n  - A is_a Y\nfacts:\n  - A is_a X\n'
        )

    def test_query_name(self: Self) -> None:
        """Avoid overwriting existing queries with a temporary selection."""
        source = 'queries:\n  repl_query:\n  repl_query_:'
        result = temporary(source, 'select', '?x where ?x is_a Square')
        assert result.splitlines()[1] == '  repl_query__:'


# !SECTION
