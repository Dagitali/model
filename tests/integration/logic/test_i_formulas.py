"""
:mod:`tests.integration.logic.test_i_formulas` module.

Resolve formulas and propositions across module boundaries.
"""

from typing import Self

from modellang_core import v1
from tests import EXAMPLES
from tests.support.cli import cli_error, execute
from tests.support.workspace import ModuleSuite

# SECTION: TESTS


class TestFormulaImports(ModuleSuite):
    """Resolve first-order formulas across module boundaries."""

    def test_between(self: Self) -> None:
        """Prove endpoint symmetry without moving the middle point."""
        path = EXAMPLES / 'logic/between.model'
        assert v1.ask('Between(C, B, A)', file=path)['status'] == 'PROVED'
        assert v1.ask('Between(A, C, B)', file=path)['status'] == 'UNKNOWN'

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

    def test_imported_predicate(self: Self) -> None:
        """Locate the second call when only its argument count is wrong."""
        (self.root / 'lib.model').write_bytes(
            (EXAMPLES / 'logic/between.model').read_bytes(),
        )
        source = """ontology: Root
version: 1
imports:
  g: lib.model
theorems:
  check: g.Between(g.A, g.B, g.C) ⇒ g.Between(g.C, g.B, g.A)
"""
        ok, out = execute(source, self.path)
        assert ok, out
        broken = source.replace('g.C, g.B, g.A', 'g.C, g.B')
        self.path.write_text(broken, encoding='utf8')
        error = cli_error('check', self.path)
        column = broken.splitlines()[-1].rindex('g.Between') + 1
        assert (
            f':6:{column}: E001 line 6: g.Between expects 3 arguments, got 2' in error
        )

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

    def test_quantified_imports(self: Self) -> None:
        """Ask about imported classes with and without an equality premise."""
        example = (EXAMPLES / 'logic/quantifiers.model').read_text(encoding='utf8')
        library = self.root / 'mice.model'
        library.write_text(example, encoding='utf8')
        self.path.write_text(
            'ontology: Root\nversion: 1\nimports:\n  m: mice.model\n',
            encoding='utf8',
        )
        assert v1.ask('m.Small(m.Jerry)', file=self.path)['status'] == 'PROVED'
        goal = 'exists! ?x: m.Mouse. m.Small(?x)'
        assert v1.ask(goal, file=self.path)['status'] == 'PROVED'
        library.write_text(example.partition('  at_most_one:')[0], encoding='utf8')
        assert v1.ask(goal, file=self.path)['status'] == 'UNKNOWN'


# !SECTION
