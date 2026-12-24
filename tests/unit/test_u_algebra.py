"""
:mod:`tests.unit.test_u_algebra` module.

Test exact algebra, integer arithmetic and induction.

Notes
-----
Cover invalid expressions and induction claims that fail at the base case.
"""

from functools import partial
from typing import Self
from unittest.mock import patch

import pytest
import sympy  # type: ignore[import-untyped]

from modellang_core.syntax import parse
from tests.support.cli import execute

# SECTION: CONSTANTS


HEADER = 'ontology: Test\nversion: 1\n'
ALGEBRA = """symbols:
  x: Real
  y: Real
  n: Integer
  q: Rational
  k: Natural
algebra:
"""


run_algebra = partial(execute, header=HEADER)

# !SECTION


# SECTION: TESTS


class TestAlgebra:
    """Exercise exact algebra, integer arithmetic and induction."""

    def test_exact_algebra(self: Self) -> None:
        """Verify exact symbolic identities."""
        ok, out = run_algebra(
            ALGEBRA
            + """  a: expand((x + 1)^2)
  b: simplify(x + 3*x - 2*x)
  c: factor(x^2 - 1)
  d: expand((x + 0.5)^2)
  signed: simplify(-x/2)""",
        )
        assert ok
        assert 'x^2 + 2*x + 1' in out
        assert 'b = 2*x' in out
        assert '(x - 1)*(x + 1)' in out
        assert '1/4' in out
        assert 'signed = -x/2' in out

    def test_named_constants(self: Self) -> None:
        """Use exact numeric coefficients and reject set-valued constants."""
        body = ALGEBRA + '  result: simplify(rate*x)'
        ok, output = run_algebra('numbers:\n  rate: 1/3\n' + body)
        assert ok and 'result = x/3' in output
        with pytest.raises(ValueError, match='only numeric constants'):
            run_algebra('sets:\n  rate: {1}\n' + body)

    def test_solving(self: Self) -> None:
        """Check solutions against declared domains."""
        ok, out = run_algebra(
            ALGEBRA
            + """  real: solve(x^2 = 2, x)
  limited: solve(n^2 = 2, n)
  nonnegative: solve(k^2 = 4, k)
  fraction: solve(3*q = 1, q)
  closed: solve(x^2 ≤ 4, x)
  strict: solve(x^2 < 4, x)
  always: solve(x-x < 1, x)
  never: solve(x-x > 1, x)""",
        )
        assert ok
        for result in (
            '-sqrt(2)',
            'limited = EmptySet',
            'nonnegative = {2}',
            'fraction = {1/3}',
            'Interval(-2, 2)',
            'Interval.open(-2, 2)',
            'always = Reals',
            'never = EmptySet',
        ):
            assert result in out

    @pytest.mark.parametrize(
        ('expression', 'diagnostic'),
        [
            ('expand(x/y)', 'nonzero constant'),
            ('solve(x+y=0,x)', 'univariate problem'),
            ('factor(x^-2)', 'exponent must be an integer'),
            ('solve(x,x)', 'use solve'),
            ('simplify(3/0)', 'nonzero constant'),
            ('expand(z)', 'undeclared name'),
            ('factor(1,x)', 'wrong argument count'),
        ],
    )
    def test_invalid_algebra(
        self: Self,
        expression: str,
        diagnostic: str,
    ) -> None:
        """
        Reject invalid algebraic expressions.

        Parameters
        ----------
        expression, diagnostic : str
            Invalid operation and expected reason for rejecting it.
        """
        with pytest.raises(ValueError, match=diagnostic):
            parse(f'{HEADER}{ALGEBRA}  result: {expression}')

    def test_unresolved_solution(self: Self) -> None:
        """Keep unresolved solver conditions out of exact results."""
        x = sympy.Symbol('x')
        unresolved = sympy.ConditionSet(x, x > 0, sympy.S.Reals)
        with (
            patch.object(sympy, 'solveset', return_value=unresolved),
            pytest.raises(ValueError, match='unresolved condition'),
        ):
            parse(HEADER + ALGEBRA + '  result: solve(x = 0, x)')

    def test_symbols_only(self: Self) -> None:
        """Allow declarations without operations and diagnose missing SymPy."""
        source = HEADER + 'symbols:\n  x: Real'
        parse(source)
        with (
            patch.dict('sys.modules', sympy=None),
            pytest.raises(ValueError, match='symbolic algebra requires sympy'),
        ):
            parse(source)

    def test_integers(self: Self) -> None:
        """Evaluate integer operations."""
        ok, _ = run_algebra("""theorems:
  signed: gcf(-24, 36, 60) = 12 ∧ lcm(-4, 6) = 12
  zero: gcd(0, 0) = 0 ∧ lcm(3, 0) = 0
  convention: divides(0, 0) ∧ ¬divides(0, 2)
  self_divisor: ∀ ?n: Integer. divides(?n, ?n)
  signed_mod: mod(-1, 12) = 11
  congruence: congruent(-3, 7, 5)
  residues: ∀ ?n: Integer. congruent(?n + 7, ?n, 7)
  power: ∀ ?n: Integer. divides(2, ?n^2 - ?n)""")
        assert ok

    def test_induction(self: Self) -> None:
        """Verify induction obligations."""
        ok, out = run_algebra("""theorems:
  squares: ∀ ?n: Natural. ?n^2 ≥ ?n
strategies:
  squares: induction""")
        assert ok
        for step in ('Base case', 'Induction hypothesis', 'Successor case', 'PROVED'):
            assert step in out

    def test_false_base(self: Self) -> None:
        """Reject a false base case."""
        ok, out = run_algebra("""theorems:
  wrong: ∀ ?n: Natural. ?n > 0
strategies:
  wrong: induction""")
        assert not ok
        assert 'Base case' in out
        assert 'Successor case' not in out
        assert 'REFUTED' in out

    def test_false_successor(self: Self) -> None:
        """Reject a false successor case."""
        ok, out = run_algebra("""theorems:
  wrong: ∀ ?n: Natural. ?n = 0
strategies:
  wrong: induction""")
        assert not ok
        assert 'Successor case' in out
        assert 'NOT ESTABLISHED' in out

    def test_wrong_step_blocks_true_claim(self: Self) -> None:
        """Require a valid proof step even for a true conclusion."""
        ok, out = run_algebra("""lemmas:
  valid: ∀ ?n: Integer. ?n = ?n
strategies:
  valid:
    method: direct
    steps:
      - ?n = 1
theorems:
  independent: ∀ ?n: Integer. ?n = 1""")
        assert not ok
        assert 'UNPROVED lemma Test.valid' in out
        assert 'REFUTED theorem Test.independent' in out

    @pytest.mark.parametrize('method', ('induction', 'contraposition', 'guess'))
    def test_strategy_restrictions(
        self: Self,
        method: str,
    ) -> None:
        """
        Enforce strategy restrictions.

        Parameters
        ----------
        method : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            run_algebra(
                'theorems:\n  identity: ∀ ?n: Integer. ?n = ?n\nstrategies:\n  identity: '
                + method,
            )

    def test_no_assumption_leak(self: Self) -> None:
        """Keep local assumptions from leaking into later goals."""
        ok, out = run_algebra("""classes:
  - P
  - Q
individuals:
  - a
axioms:
  inclusion: ∀ ?x. P(?x) ⇒ Q(?x)
theorems:
  implication: P(a) ⇒ Q(a)
  missing: Q(a)
strategies:
  implication: direct""")
        assert not ok
        assert 'PROVED theorem Test.implication' in out
        assert 'UNKNOWN theorem Test.missing' in out

    def test_correct_and_incorrect_contraposition(self: Self) -> None:
        """Check valid and invalid uses of contraposition."""
        ok, out = run_algebra("""theorems:
  forward: ∀ ?n: Integer. divides(4, ?n) ⇒ divides(2, ?n)
  reverse: ∀ ?n: Integer. divides(2, ?n) ⇒ divides(4, ?n)
strategies:
  forward: contraposition
  reverse: contraposition""")
        assert not ok
        assert 'PROVED theorem Test.forward' in out
        assert 'REFUTED theorem Test.reverse' in out

    def test_contradiction(self: Self) -> None:
        """Check proof by contradiction."""
        ok, out = run_algebra("""theorems:
  odd: ∀ ?n: Integer. ¬(2 * ?n = 1)
strategies:
  odd: contradiction""")
        assert ok
        assert 'No assignment satisfies' in out


# !SECTION
