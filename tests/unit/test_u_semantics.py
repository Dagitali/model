"""
:mod:`tests.unit.test_u_semantics` module.

Test directionality in normalized class relationships.
"""

from typing import Self

from modellang_core.semantics import canonical

# SECTION: TESTS


class TestSemanticNormalization:
    """Exercise semantic normalization."""

    def test_symmetric_exclusion(self: Self) -> None:
        """Normalize exclusion symmetrically and preserve inclusion order."""
        assert canonical(('none', 'B', 'isa', 'A')) == ('none', 'A', 'isa', 'B')
        assert canonical(('all', 'B', 'isa', 'A')) == ('all', 'B', 'isa', 'A')


# !SECTION
