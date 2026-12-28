"""
:mod:`tests.integration.logic.test_i_formulas` module.

Resolve formulas and propositions across module boundaries.
"""

from typing import Self

from tests.support.cli import cli_error, execute
from tests.support.workspace import ModuleSuite

# SECTION: TESTS


class TestFormulaImports(ModuleSuite):
    """Resolve first-order formulas across module boundaries."""

    def test_imported_class_diagnostic(self: Self) -> None:
        """Keep the individual lookup error for an imported class call."""
        (self.root / 'lib.model').write_text(
            'ontology: Lib\nversion: 1\nclasses:\n  - A\n',
            encoding='utf8',
        )
        self.path.write_text(
            'ontology: Root\nversion: 1\nimports:\n  lib: lib.model\n'
            'theorems:\n  bad: lib.A(missing)\n',
            encoding='utf8',
        )
        error = cli_error('check', self.path)
        assert 'line 6: missing: expected individual, found undeclared name' in error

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
