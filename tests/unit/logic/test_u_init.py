"""
:mod:`tests.unit.logic.test_u_init` module.

Check the public Horn operations after package initialization.
"""

from typing import Self

import modellang_core
from modellang_core.logic import horn

# SECTION: TESTS


class TestLogicPackage:
    """Preserve the package root's public proof operations."""

    def test_exports(self: Self) -> None:
        """Expose the Horn implementation directly through the root API."""
        assert modellang_core.close is horn.close
        assert modellang_core.verify is horn.verify


# !SECTION
