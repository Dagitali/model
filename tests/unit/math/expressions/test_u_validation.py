"""
:mod:`tests.unit.math.expressions.test_u_validation` module.

Test mathematical declarations and imports.
"""

from typing import Self

from tests.support import InvalidInputSuite
from tests.support.workspace import ModuleSuite

from . import run_math

# SECTION: TESTS


class TestDeclarations:
    """Check mathematical and logical declarations together."""

    def test_mixed_file(self: Self) -> None:
        """Evaluate mixed logical and mathematical declarations."""
        assert run_math("""classes:
  - Person
instances:
  Ada: Person
theorems:
  horn: Person(Ada)
  numeric: 2 * 3 = 6""")[0]


class TestMathImports(ModuleSuite):
    """Resolve mathematical symbols across module boundaries."""

    def test_import(self: Self) -> None:
        """Resolve imported mathematical declarations."""
        (self.root / 'a.model').write_text(
            'ontology: Lib\nversion: 1\nsets:\n  A: {1,2}',
            encoding='utf-8',
        )
        ok, out = run_math(
            'imports:\n  lib: a.model\nevaluate:\n  size: card(lib.A)\ntheorems:\n  membership: 1 ∈ lib.A',
            self.path,
        )
        assert ok
        assert 'size = 2' in out


@InvalidInputSuite.cases(
    [
        ('natural_functions:\n  f: 1', 'line 4: expected function(?n): expression'),
        (
            'functions:\n  f:\n    domain: {1}\n    codomain: {1}\n    rule: x ↦ 1',
            'line 4 (f): expected ?x ↦ expression',
        ),
        (
            'binary_relations:\n  R:\n    on: {1}\n    rule: (?x, ?x) ↦ ?x = 1',
            'line 4 (R): expected (?x, ?y) ↦ condition',
        ),
        (
            'evaluate:\n  result: ∀ ?x: Natural. ?x = ?x',
            'expected a numeric type or finite domain',
        ),
        (
            'theorems:\n  equality: 1 = 1\nstrategies:\n  equality:\n'
            '    method: direct\n    steps:\n      - 1 = 1',
            'line 6: steps require a numeric universal claim',
        ),
        ('axioms:\n  bad: 1 + 1 = 3', 'inconsistent'),
        ('theorems:\n  bad: ∀ ?x ∈ ℤ. ?x ∈ {{1}}', 'expected numeric set'),
    ],
)
class TestInvalidMathClaims(InvalidInputSuite):
    """Reject invalid declarations, proof plans, and premises."""

    parse_input = staticmethod(run_math)


# !SECTION
