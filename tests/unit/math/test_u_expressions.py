"""
:mod:`tests.unit.math.test_u_expressions` module.

Test exact calculations and finite structures.

Notes
-----
Check operator precedence, domain constraints, and invalid functions.
"""

from functools import partial
from typing import Self

import pytest

from tests.support import InvalidInputSuite
from tests.support.cli import execute
from tests.support.workspace import ModuleSuite

# SECTION: CONSTANTS


BASE = 'ontology: T\nversion: 1\n'


run_math = partial(execute, header=BASE)

# !SECTION


# SECTION: TESTS


class TestMathematics:
    """Exercise exact calculations and finite structures."""

    @pytest.mark.parametrize(
        'claim',
        [
            '2 + 3 * 4^2 = 50',
            '-2^2 = -4',
            '2^3^2 = 512',
            '7^0 = 1',
            '0^0 = 1',
            '(2^53 + 1) / 3 - 2^53 / 3 = 1/3',
            'mod(2^53 + 1, 2) = 1',
            'gcd(-12, 0, 18) = gcf(12, 18)',
            'gcf(0, 0) = 0',
            'lcm(-6, 15, 10) = 30',
            'lcm(0, -6) = 0',
            'abs(-3 / 2) = 1.5',
            '1/3 + 1/6 = 0.5',
            '0.1 + 0.2 = 0.3',
            '3 / (-2) = -1.5',
            '0 ∈ ℕ ∧ -1 ∉ ℕ',
            '-2 ∈ ℤ ∧ 1/3 ∉ ℤ',
            '1/3 ∈ ℚ',
            'ℕ ⊂ ℤ ∧ ℤ ⊂ ℚ ∧ ℚ ⊂ ℝ',
            '∀ ?n: Integer. ?n + 1 > ?n',
            '∃ ?r: Real. ?r^2 = 2',
            '∀ ?n ∈ ℤ. ?n ∈ ℚ',
            '∃ ?r ∈ ℝ. ?r = 1/2 ∧ ?r ∈ ℚ',
            '∀ ?n ∈ ℤ. ?n ∈ ℕ ⇔ ?n ≥ 0',
            '∀ ?r ∈ ℝ. ?r / 2 + ?r / 2 = ?r',
            '∀ ?n ∈ ℤ. ?n ∉ {1,2} ⇔ (?n ≠ 1 ∧ ?n ≠ 2)',
            '∀ ?n ∈ ℤ. ∃ ?m ∈ {0,1}. ?m ≠ ?n',
            '{1,2} ⊆ ℕ',
            '{} = ∅',
            '∀ ?x ∈ ∅. ?x ≠ ?x',
            '¬(∃ ?x ∈ ∅. ?x = ?x)',
            '{1,2} × ∅ = ∅',
            'product({1},{2}) = {(1,2)}',
        ],
    )
    def test_theorem(
        self: Self,
        claim: str,
    ) -> None:
        """
        Check precedence, associativity, domain membership, and vacuous truth.

        Parameters
        ----------
        claim : str
            Closed formula over numeric domains or finite sets.
        """
        ok, out = run_math(f'theorems:\n  claim: {claim}')
        assert ok, out
        assert 'PROVED theorem T.claim' in out

    def test_graph(self: Self) -> None:
        """Inspect a function graph."""
        assert run_math("""functions:
  f:
    domain: {1,2}
    codomain: {2,3}
    graph: {(1,2),(2,2)}
theorems:
  value: f(2) = 2
  range_check: range(f) = {2}
  codomain_check: range(f) ⊂ codomain(f)
  subset_image: image(f,{1}) = {2}""")[0]

    def test_integer_refutation(self: Self) -> None:
        """Refute an impossible integer equation."""
        ok, out = run_math('theorems:\n  false_claim: ∃ ?x ∈ ℤ. ?x^2 = 2')
        assert not ok
        assert 'REFUTED theorem T.false_claim' in out

    def test_mixed_file(self: Self) -> None:
        """Evaluate mixed logical and mathematical declarations."""
        assert run_math("""classes:
  - Person
instances:
  Ada: Person
theorems:
  horn: Person(Ada)
  numeric: 2 * 3 = 6""")[0]

    def test_relations(self: Self) -> None:
        """Check finite relation properties."""
        assert run_math("""binary_relations:
  diagonal:
    on: {1,2}
    rule: (?a, ?b) ↦ ?a = ?b
  chain:
    on: {1,2,3}
    graph: {(1,2),(2,3)}
theorems:
  both: symmetric(diagonal) ∧ antisymmetric(diagonal)
  missing: ¬transitive(chain) ∧ ¬reflexive(chain)
  direction: chain(1,2) ∧ ¬chain(2,1)""")[0]

    def test_sets(self: Self) -> None:
        """Evaluate finite set operations."""
        ok, out = run_math("""sets:
  A: {3, 1, 2, 2}
  B: {2, 3}
evaluate:
  sorted_values: A
  nested_values: {{2},{1}}
theorems:
  difference: A ∖ B = {1}
  proper: B ⊂ A
  equal: A ⊆ A ∧ ¬(A ⊂ A)
  nested: {1, 2} ∈ {{1, 2}, {2, 3}}
  complement_identity: complement(B,A) ∪ B = A""")
        assert ok
        assert 'sorted_values = {1, 2, 3}' in out
        assert 'nested_values = {{1}, {2}}' in out

    def test_tuples(self: Self) -> None:
        """Preserve tuple order."""
        assert run_math("""tuples:
  t: (1,2,3)
theorems:
  order: (1,2) ≠ (2,1)
  grouping: t ≠ ((1,2),3)
  product_order: {1,2} × {3} = {(1,3),(2,3)}""")[0]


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


@InvalidInputSuite.cases(
    [
        ('{(1,1)}', 'missing function output'),
        ('{(1,1),(1,2),(2,1)}', 'multiple outputs'),
        ('{(1,1),(2,9)}', 'outside domain × codomain'),
        ('{(1,1),(2,1),(3,1)}', 'outside domain × codomain'),
        ('{1,2}', 'expected ordered pairs'),
    ],
)
class TestInvalidFunctionGraphs(InvalidInputSuite):
    """Reject invalid function definitions."""

    prefix = (
        BASE + 'functions:\n  f:\n    domain: {1,2}\n    codomain: {1,2}\n    graph: '
    )


@InvalidInputSuite.cases(
    [
        ('()', 'empty parentheses'),
        ('*', 'unexpected token *'),
        ('mod(1,0)', 'positive integer constant'),
        ('mod(3,-2)', 'positive integer constant'),
        ('gcf(1/2,3)', 'gcf requires integers'),
        ('divides(2)', 'wrong argument count for divides'),
        ('congruent(2,3,0)', 'positive integer constant'),
        ('3/0', 'nonzero constant'),
        ('3^(-1)', 'integer exponent'),
        ('complement({2},{1})', 'outside complement universe'),
        ('3 ∪ 4', 'expected a finite set'),
        ('abs({1})', 'abs expects a constant'),
        ('2 + true', 'expected numbers'),
        ('3 + ?x', 'free variable ?x'),
        ('3 ^ 1001', 'integer exponent'),
        ('3 + (4', 'expected ), found end'),
        ('unknown(2)', 'undeclared name'),
        ('1 + 2 extra', 'unexpected token extra'),
    ],
)
class TestInvalidMathExpressions(InvalidInputSuite):
    """Reject invalid integer operands and malformed math expressions."""

    prefix = BASE + 'evaluate:\n  result: '


# !SECTION
