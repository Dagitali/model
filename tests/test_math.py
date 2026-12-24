"""
:mod:`tests.test_math` module.

Test exact calculations and finite structures.

Notes
-----
Check operator precedence, domain constraints and invalid functions.
"""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core import run
from modellang_core.syntax import parse

# SECTION: CONSTANTS


BASE = 'ontology: T\nversion: 1\n'


# !SECTION


# SECTION: FUNCTIONS


def execute(body, path=None):
    """
    Run declarations under the common header and capture the output.

    Parameters
    ----------
    body : str
        Declarations to append to the test ontology.
    path : Path, optional
        Location of the source or artifact.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    stream = io.StringIO()
    with redirect_stdout(stream):
        ok = run(BASE + body, path)
    return ok, stream.getvalue()


# !SECTION


# SECTION: TESTS


class MathTests(unittest.TestCase):
    """Exercise exact calculations and finite structures."""

    def test_precedence(self):
        """Check precedence and associativity."""
        ok, _ = execute("""theorems:
  precedence: 2 + 3 * 4^2 = 50
  unary: -2^2 = -4
  assoc: 2^3^2 = 512
  fractions: 1/3 + 1/6 = 0.5
  decimal: 0.1 + 0.2 = 0.3
  negative: 3 / (-2) = -1.5""")
        self.assertTrue(ok)

    def test_domains(self):
        """Check membership in numeric domains."""
        ok, _ = execute("""theorems:
  natural: 0 ∈ ℕ ∧ -1 ∉ ℕ
  integer: -2 ∈ ℤ ∧ 1/3 ∉ ℤ
  rational: 1/3 ∈ ℚ
  hierarchy: ℕ ⊂ ℤ ∧ ℤ ⊂ ℚ ∧ ℚ ⊂ ℝ
  arithmetic: ∀ ?n: Integer. ?n + 1 > ?n
  root: ∃ ?r: Real. ?r^2 = 2""")
        self.assertTrue(ok)

    def test_integer_refutation(self):
        """Refute an impossible integer equation."""
        ok, out = execute('theorems:\n  false_claim: ∃ ?x ∈ ℤ. ?x^2 = 2')
        self.assertFalse(ok)
        self.assertIn('REFUTED', out)

    def test_empty(self):
        """Handle empty sets and vacuous quantification."""
        self.assertTrue(
            execute("""theorems:
  empty: {} = ∅
  vacuous: ∀ ?x ∈ ∅. ?x ≠ ?x
  none: ¬(∃ ?x ∈ ∅. ?x = ?x)
  product_empty: {1,2} × ∅ = ∅""")[0],
        )

    def test_sets(self):
        """Evaluate finite set operations."""
        ok, out = execute("""sets:
  A: {3, 1, 2, 2}
  B: {2, 3}
evaluate:
  sorted_values: A
theorems:
  difference: A ∖ B = {1}
  proper: B ⊂ A
  equal: A ⊆ A ∧ ¬(A ⊂ A)
  nested: {1, 2} ∈ {{1, 2}, {2, 3}}
  complement_identity: complement(B,A) ∪ B = A""")
        self.assertTrue(ok)
        self.assertIn('sorted_values = {1, 2, 3}', out)

    def test_tuples(self):
        """Preserve tuple order."""
        self.assertTrue(
            execute("""tuples:
  t: (1,2,3)
theorems:
  order: (1,2) ≠ (2,1)
  grouping: t ≠ ((1,2),3)
  product_order: {1,2} × {3} = {(1,3),(2,3)}""")[0],
        )

    def test_graph(self):
        """Inspect a function graph."""
        self.assertTrue(
            execute("""functions:
  f:
    domain: {1,2}
    codomain: {2,3}
    graph: {(1,2),(2,2)}
theorems:
  value: f(2) = 2
  range_check: range(f) = {2}
  codomain_check: range(f) ⊂ codomain(f)
  subset_image: image(f,{1}) = {2}""")[0],
        )

    def test_invalid_function(self):
        """Reject invalid function definitions."""
        for graph in [
            '{(1,1)}',
            '{(1,1),(1,2),(2,1)}',
            '{(1,1),(2,9)}',
            '{(1,1),(2,1),(3,1)}',
            '{1,2}',
        ]:
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                parse(
                    BASE
                    + 'functions:\n  f:\n    domain: {1,2}\n    codomain: {1,2}\n    graph: '
                    + graph,
                )

    def test_relations(self):
        """Check finite relation properties."""
        self.assertTrue(
            execute("""binary_relations:
  diagonal:
    on: {1,2}
    rule: (?a, ?b) ↦ ?a = ?b
  chain:
    on: {1,2,3}
    graph: {(1,2),(2,3)}
theorems:
  both: symmetric(diagonal) ∧ antisymmetric(diagonal)
  missing: ¬transitive(chain) ∧ ¬reflexive(chain)
  direction: chain(1,2) ∧ ¬chain(2,1)""")[0],
        )

    def test_invalid_expressions(self):
        """Reject malformed mathematical expressions."""
        for bad in [
            '3/0',
            '3^(-1)',
            'complement({2},{1})',
            '3 ∪ 4',
            'abs({1})',
            '2 + true',
            '3 + ?x',
            '3 ^ 1001',
            '3 + (4',
            'unknown(2)',
            '1 + 2 extra',
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(BASE + 'evaluate:\n  result: ' + bad)

    def test_import(self):
        """Resolve imported mathematical declarations."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'entry.model'
            (path.parent / 'a.model').write_text(
                'ontology: Lib\nversion: 1\nsets:\n  A: {1,2}',
            )
            ok, out = execute(
                'imports:\n  lib: a.model\nevaluate:\n  size: card(lib.A)\ntheorems:\n  membership: 1 ∈ lib.A',
                path,
            )
            self.assertTrue(ok)
            self.assertIn('size = 2', out)

    def test_reject_false_premise(self):
        """Reject a false mathematical premise."""
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            execute('axioms:\n  bad: 1 + 1 = 3')

    def test_mixed_file(self):
        """Evaluate mixed logical and mathematical declarations."""
        self.assertTrue(
            execute("""classes:
  - Person
instances:
  Ada: Person
theorems:
  horn: Person(Ada)
  numeric: 2 * 3 = 6""")[0],
        )


# !SECTION
