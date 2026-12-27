"""
:mod:`tests.unit.logic.test_u_modal` module.

Test world identifiers in finite modal frames.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.logic import modal

# SECTION: TESTS


class TestModalFrames:
    """Exercise modal frames."""

    def test_duplicate_world(self: Self) -> None:
        """Require distinct world identifiers."""
        array: Callable[[str], list[str]] = modal.array
        with pytest.raises(ValueError, match='distinct identifiers'):
            array('[Here, Here]')


# !SECTION
