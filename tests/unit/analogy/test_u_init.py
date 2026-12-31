"""
:mod:`tests.unit.analogy.test_u_init` module.

Check the public analogy functions.
"""

from typing import Self

import modellang_core as core
from modellang_core import analogy
from modellang_core.analogy import suggestion, transfer, verification

# SECTION: TESTS


class TestInit:
    """Check the public analogy functions."""

    def test_exports(self: Self) -> None:
        """Keep the package and root functions identical."""
        assert (
            core.suggest_analogies
            is analogy.suggest_analogies
            is suggestion.suggest_analogies
        )
        assert (
            core.transfer_analogy
            is analogy.transfer_analogy
            is transfer.transfer_analogy
        )
        assert (
            core.verify_analogy is analogy.verify_analogy is verification.verify_analogy
        )


# !SECTION
