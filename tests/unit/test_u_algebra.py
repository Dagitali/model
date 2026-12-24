"""
:mod:`tests.unit.test_u_algebra` module.

Test exact algebra, integer arithmetic and induction.

Notes
-----
Cover invalid expressions and induction claims that fail at the base case.
"""

import io
from contextlib import redirect_stdout
from typing import Self

import pytest

import modellang_core as model
from modellang_core.syntax import parse

# SECTION: CONSTANTS


HEAD = 'ontology: Test\nversion: 1\n'
ALG = """symbols:
  x: Real
  y: Real
  n: Integer
  q: Rational
  k: Natural
algebra:
"""


# !SECTION


# SECTION: FUNCTIONS


def run(text: str) -> tuple[bool, str]:
    """
    Run an algebra example and capture its status and output.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = model.run(HEAD + text)
    return ok, buf.getvalue()


# !SECTION


# SECTION: TESTS


class TestAlgebra:
    """Exercise exact algebra, integer arithmetic and induction."""

    def test_exact_algebra(self: Self) -> None:
        """Verify exact symbolic identities."""
        _, out = run(
            ALG
            + """  a: expand((x + 1)^2)
  b: simplify(x + 3*x - 2*x)
  c: factor(x^2 - 1)
  d: expand((x + 0.5)^2)""",
        )
        assert 'x^2 + 2*x + 1' in out
        assert 'b = 2*x' in out
        assert '(x - 1)*(x + 1)' in out
        assert '1/4' in out

    def test_solving(self: Self) -> None:
        """Check solutions against declared domains."""
        _, out = run(
            ALG
            + """  real: solve(x^2 = 2, x)
  limited: solve(n^2 = 2, n)
  nonnegative: solve(k^2 = 4, k)
  fraction: solve(3*q = 1, q)
  closed: solve(x^2 ≤ 4, x)
  strict: solve(x^2 < 4, x)""",
        )
        for result in (
            '-sqrt(2)',
            'limited = EmptySet',
            'nonnegative = {2}',
            'fraction = {1/3}',
            'Interval(-2, 2)',
            'Interval.open(-2, 2)',
        ):
            assert result in out

    @pytest.mark.parametrize(
        'expr',
        [
            'expand(x/y)',
            'solve(x+y=0,x)',
            'factor(x^-2)',
            'solve(x,x)',
            'simplify(3/0)',
            'expand(z)',
            'factor(1,x)',
        ],
    )
    def test_invalid_algebra(
        self: Self,
        expr: str,
    ) -> None:
        """
        Reject invalid algebraic expressions.

        Parameters
        ----------
        expr : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(HEAD + ALG + '  result: ' + expr)

    def test_integers(self: Self) -> None:
        """Evaluate integer operations."""
        ok, _ = run("""theorems:
  signed: gcf(-24, 36, 60) = 12 ∧ lcm(-4, 6) = 12
  zero: gcd(0, 0) = 0 ∧ lcm(3, 0) = 0
  convention: divides(0, 0) ∧ ¬divides(0, 2)
  signed_mod: mod(-1, 12) = 11
  congruence: congruent(-3, 7, 5)
  residues: ∀ ?n: Integer. congruent(?n + 7, ?n, 7)
  power: ∀ ?n: Integer. divides(2, ?n^2 - ?n)""")
        assert ok

    @pytest.mark.parametrize(
        'bad',
        [
            'mod(1,0)',
            'mod(3,-2)',
            'gcf(1/2,3)',
            'divides(2)',
            'congruent(2,3,0)',
        ],
    )
    def test_integer_errors(
        self: Self,
        bad: str,
    ) -> None:
        """
        Detect invalid integer operands.

        Parameters
        ----------
        bad : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(HEAD + 'evaluate:\n  bad: ' + bad)

    def test_induction(self: Self) -> None:
        """Verify induction obligations."""
        ok, out = run("""theorems:
  squares: ∀ ?n: Natural. ?n^2 ≥ ?n
strategies:
  squares: induction""")
        assert ok
        for step in ('Base case', 'Induction hypothesis', 'Successor case', 'PROVED'):
            assert step in out

    def test_false_base(self: Self) -> None:
        """Reject a false base case."""
        ok, out = run("""theorems:
  wrong: ∀ ?n: Natural. ?n > 0
strategies:
  wrong: induction""")
        assert not ok
        assert 'Base case' in out
        assert 'Successor case' not in out
        assert 'REFUTED' in out

    def test_false_successor(self: Self) -> None:
        """Reject a false successor case."""
        ok, out = run("""theorems:
  wrong: ∀ ?n: Natural. ?n = 0
strategies:
  wrong: induction""")
        assert not ok
        assert 'Successor case' in out
        assert 'NOT ESTABLISHED' in out

    def test_wrong_step_blocks_true_claim(self: Self) -> None:
        """Require a valid proof step even for a true conclusion."""
        ok, out = run("""lemmas:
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
            run(
                'theorems:\n  identity: ∀ ?n: Integer. ?n = ?n\nstrategies:\n  identity: '
                + method,
            )

    def test_no_assumption_leak(self: Self) -> None:
        """Keep local assumptions from leaking into later goals."""
        ok, out = run("""classes:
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
        ok, out = run("""theorems:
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
        ok, out = run("""theorems:
  odd: ∀ ?n: Integer. ¬(2 * ?n = 1)
strategies:
  odd: contradiction""")
        assert ok
        assert 'No assignment satisfies' in out


# !SECTION
