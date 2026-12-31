"""
:mod:`tests.unit.analogy.test_u_theory` module.

Test variable normalization in analogy mappings.
"""

from typing import Self

from modellang_core.analogy.theory import formula
from modellang_core.logic.formulas import normalized

# SECTION: TESTS


class TestAnalogyTerms:
    """Exercise analogy terms."""

    def test_formula(self: Self) -> None:
        """Qualify class and individual names with the overlay alias."""
        assert (
            formula(('atom', 'isa', 'Ecology.Oak', 'Ecology.Tree'), 'domain.')
            == 'domain.Tree(domain.Oak)'
        )

    def test_variable_identity(self: Self) -> None:
        """Preserve repeated variables across nested terms."""
        term = ('edge', '?a', ('edge', '?b', '?a'))
        assert normalized(term) == (  # type: ignore[no-untyped-call]
            'edge',
            '?0',
            ('edge', '?1', '?0'),
        )


# !SECTION
