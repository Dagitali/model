"""
:mod:`tests.test_algebra` module.

Test exact algebra, integer arithmetic and induction.

Notes
-----
Cover invalid expressions and induction claims that fail at the base case.
"""

import io
import unittest
from contextlib import redirect_stdout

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


def run(text):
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


class AlgebraTests(unittest.TestCase):
    """Exercise exact algebra, integer arithmetic and induction."""

    def test_exact_algebra(self):
        """Verify exact symbolic identities."""
        _, out = run(
            ALG
            + """  a: expand((x + 1)^2)
  b: simplify(x + 3*x - 2*x)
  c: factor(x^2 - 1)
  d: expand((x + 0.5)^2)""",
        )
        self.assertIn('x^2 + 2*x + 1', out)
        self.assertIn('b = 2*x', out)
        self.assertIn('(x - 1)*(x + 1)', out)
        self.assertIn('1/4', out)

    def test_solving(self):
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
            self.assertIn(result, out)

    def test_invalid_algebra(self):
        """Reject invalid algebraic expressions."""
        for expr in [
            'expand(x/y)',
            'solve(x+y=0,x)',
            'factor(x^-2)',
            'solve(x,x)',
            'simplify(3/0)',
            'expand(z)',
            'factor(1,x)',
        ]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                parse(HEAD + ALG + '  result: ' + expr)

    def test_integers(self):
        """Evaluate integer operations."""
        ok, _ = run("""theorems:
  signed: gcf(-24, 36, 60) = 12 ∧ lcm(-4, 6) = 12
  zero: gcd(0, 0) = 0 ∧ lcm(3, 0) = 0
  convention: divides(0, 0) ∧ ¬divides(0, 2)
  signed_mod: mod(-1, 12) = 11
  congruence: congruent(-3, 7, 5)
  residues: ∀ ?n: Integer. congruent(?n + 7, ?n, 7)
  power: ∀ ?n: Integer. divides(2, ?n^2 - ?n)""")
        self.assertTrue(ok)

    def test_integer_errors(self):
        """Detect invalid integer operands."""
        for bad in [
            'mod(1,0)',
            'mod(3,-2)',
            'gcf(1/2,3)',
            'divides(2)',
            'congruent(2,3,0)',
        ]:
            with self.subTest(expr=bad), self.assertRaises(ValueError):
                parse(HEAD + 'evaluate:\n  bad: ' + bad)

    def test_induction(self):
        """Verify induction obligations."""
        ok, out = run("""theorems:
  squares: ∀ ?n: Natural. ?n^2 ≥ ?n
strategies:
  squares: induction""")
        self.assertTrue(ok)
        for step in ('Base case', 'Induction hypothesis', 'Successor case', 'PROVED'):
            self.assertIn(step, out)

    def test_false_base(self):
        """Reject a false base case."""
        ok, out = run("""theorems:
  wrong: ∀ ?n: Natural. ?n > 0
strategies:
  wrong: induction""")
        self.assertFalse(ok)
        self.assertIn('Base case', out)
        self.assertNotIn('Successor case', out)
        self.assertIn('REFUTED', out)

    def test_false_successor(self):
        """Reject a false successor case."""
        ok, out = run("""theorems:
  wrong: ∀ ?n: Natural. ?n = 0
strategies:
  wrong: induction""")
        self.assertFalse(ok)
        self.assertIn('Successor case', out)
        self.assertIn('NOT ESTABLISHED', out)

    def test_wrong_step_blocks_true_claim(self):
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
        self.assertFalse(ok)
        self.assertIn('UNPROVED lemma Test.valid', out)
        self.assertIn('REFUTED theorem Test.independent', out)

    def test_strategy_restrictions(self):
        """Enforce strategy restrictions."""
        for method in ('induction', 'contraposition', 'guess'):
            with self.subTest(method=method), self.assertRaises(ValueError):
                run(
                    'theorems:\n  identity: ∀ ?n: Integer. ?n = ?n\nstrategies:\n  identity: '
                    + method,
                )

    def test_no_assumption_leak(self):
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
        self.assertFalse(ok)
        self.assertIn('PROVED theorem Test.implication', out)
        self.assertIn('UNKNOWN theorem Test.missing', out)

    def test_correct_and_incorrect_contraposition(self):
        """Check valid and invalid uses of contraposition."""
        ok, out = run("""theorems:
  forward: ∀ ?n: Integer. divides(4, ?n) ⇒ divides(2, ?n)
  reverse: ∀ ?n: Integer. divides(2, ?n) ⇒ divides(4, ?n)
strategies:
  forward: contraposition
  reverse: contraposition""")
        self.assertFalse(ok)
        self.assertIn('PROVED theorem Test.forward', out)
        self.assertIn('REFUTED theorem Test.reverse', out)

    def test_contradiction(self):
        """Check proof by contradiction."""
        ok, out = run("""theorems:
  odd: ∀ ?n: Integer. ¬(2 * ?n = 1)
strategies:
  odd: contradiction""")
        self.assertTrue(ok)
        self.assertIn('No assignment satisfies', out)


# !SECTION
