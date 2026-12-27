"""
:mod:`tests.integration.logic.test_i_formulas` module.

Resolve formulas and propositions across module boundaries.
"""

from typing import Self

from tests.support.cli import execute
from tests.support.workspace import ModuleSuite

# SECTION: TESTS


class TestFormulaImports(ModuleSuite):
    """Resolve first-order formulas across module boundaries."""

    def test_imports(self: Self) -> None:
        """Resolve imported formula symbols."""
        (self.root / 'lib.model').write_text(
            """ontology: Logic
version: 1
classes:
  - A
  - B
individuals:
  - a
  - b
definitions:
  D(?x): A(?x) ∨ B(?x)
axioms:
  one: A(a)
lemmas:
  unproved: A(b)
""",
            encoding='utf-8',
        )
        ok, out = execute(
            """ontology: Root
version: 1
imports:
  lib: lib.model
theorems:
  imported: lib.D(lib.a)
  unsupported: lib.A(lib.b)
""",
            self.path,
        )
        assert not ok
        assert 'PROVED theorem Root.imported' in out
        assert 'UNKNOWN theorem Root.unsupported' in out

    def test_proposition_imports(self: Self) -> None:
        """Distinguish imported and local propositions with the same name."""
        (self.root / 'lib.model').write_text(
            'ontology: Lib\nversion: 1\npropositions:\n  - P\naxioms:\n  given: P\n',
            encoding='utf8',
        )
        ok, out = execute(
            """ontology: Root
version: 1
imports:
  lib: lib.model
propositions:
  - P
axioms:
  local: not P
theorems:
  distinct: lib.P xor P
""",
            self.path,
        )
        assert ok, out
        assert 'PROVED theorem Root.distinct' in out


# !SECTION
