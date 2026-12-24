"""
:mod:`tests.unit.test_u_revision` module.

Test retraction of numbered assumptions.
"""

from typing import Self

import pytest

from modellang_core.revision import without

# SECTION: TESTS


class TestPremiseRetraction:
    """Exercise premise retraction."""

    def test_unknown_number(self: Self) -> None:
        """Refuse to retract a premise without an approval marker."""
        with pytest.raises(ValueError, match='one approved premise'):
            without('facts:\n  - Tile is_a Square\n', '1')


# !SECTION
