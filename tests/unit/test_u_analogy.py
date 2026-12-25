"""
:mod:`tests.unit.test_u_analogy` module.

Test variable normalization in analogy mappings.
"""

from typing import Self

from modellang_core.analogy import normalized

# SECTION: TESTS


class TestAnalogyTerms:
    """Exercise analogy terms."""

    def test_variable_identity(self: Self) -> None:
        """Preserve repeated variables across nested terms."""
        term = ('edge', '?a', ('edge', '?b', '?a'))
        assert normalized(term) == (  # type: ignore[no-untyped-call]
            'edge',
            '?0',
            ('edge', '?1', '?0'),
        )


# !SECTION
