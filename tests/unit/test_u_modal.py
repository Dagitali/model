"""
:mod:`tests.unit.test_u_modal` module.

Test world identifiers in finite modal frames.
"""

from typing import Self

import pytest

from modellang_core.modal import array

# SECTION: TESTS


class TestModalFrames:
    """Exercise modal frames."""

    def test_duplicate_world(self: Self) -> None:
        """Require distinct world identifiers."""
        with pytest.raises(ValueError, match='distinct identifiers'):
            array('[Here, Here]')


# !SECTION
