"""
:mod:`tests.unit.test_u_resolver` module.

Test version constraints for pre-1.0 packages.
"""

from typing import Self

from modellang_core.resolver import matches

# SECTION: TESTS


class TestVersionConstraints:
    """Exercise version constraints."""

    def test_zero_major_caret(self: Self) -> None:
        """Keep caret ranges within a nonzero minor on major zero."""
        assert matches('0.2.9', '^0.2.1')
        assert not matches('0.3.0', '^0.2.1')


# !SECTION
