"""
:mod:`tests.integration.logic.test_i_horn` module.

Check Horn derivations through proof search.
"""

from typing import Self

from modellang_core import search_proofs
from tests import EXAMPLES

# SECTION: TESTS


class TestHornProofs:
    """Search for a rule derivation and a ground fact."""

    def test_horn(self: Self) -> None:
        """Search for Horn derivations."""
        f = EXAMPLES / 'proofs' / 'squares.model'
        assert (
            search_proofs(f.read_text(encoding='utf-8'), f)[0]['method']
            == 'backward chaining'
        )
        source = """ontology: Example
version: 1
classes:
  - A
  - B
  - C
instances:
  Item: A
prove:
  - Item is_a A
"""
        assert search_proofs(source)[0]['status'] == 'PROVED'


# !SECTION
