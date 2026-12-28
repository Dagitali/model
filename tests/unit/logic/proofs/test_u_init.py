"""
:mod:`tests.unit.logic.proofs.test_u_init` module.

Check the proof package boundary and the public search entry point.
"""

from typing import Self

from modellang_core import search_proofs
from modellang_core.logic import proofs
from modellang_core.logic.proofs.search import search_proofs as search

# SECTION: TESTS


class TestProofPackage:
    """Keep implementation imports explicit and the public function stable."""

    def test_search_export(self: Self) -> None:
        """Expose the original search function at the package root only."""
        assert search_proofs is search
        assert not hasattr(proofs, 'search_proofs')
        assert not hasattr(proofs, 'Prover')


# !SECTION
