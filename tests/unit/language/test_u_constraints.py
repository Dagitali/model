"""
:mod:`tests.unit.language.test_u_constraints` module.

Check the scalar bounds used in rule and fact validation.
"""

from typing import Self

from modellang_core.language.constraints import scalar

# SECTION: TESTS


class TestConstraints:
    """Check the scalar bounds used in rule and fact validation."""

    def test_zero(self: Self) -> None:
        """Accept zero only as a natural number."""
        assert scalar('0', 'Natural')
        assert not scalar('0', 'PositiveInteger')
        assert not scalar('0', 'Boolean')


# !SECTION
