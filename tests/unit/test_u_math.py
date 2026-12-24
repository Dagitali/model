"""
:mod:`tests.unit.test_u_math` module.

Test exact calculations and finite structures.

Notes
-----
Check operator precedence, domain constraints and invalid functions.
"""

import io
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import run
from modellang_core.syntax import parse

# SECTION: CONSTANTS


BASE = 'ontology: T\nversion: 1\n'


# !SECTION


# SECTION: FUNCTIONS


def execute(
    body: str,
    path: Path | None = None,
) -> tuple[bool, str]:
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


class TestMath:
    """Exercise exact calculations and finite structures."""

    def test_precedence(self: Self) -> None:
        """Check precedence and associativity."""
        ok, _ = execute("""theorems:
  precedence: 2 + 3 * 4^2 = 50
  unary: -2^2 = -4
  assoc: 2^3^2 = 512
  fractions: 1/3 + 1/6 = 0.5
  decimal: 0.1 + 0.2 = 0.3
  negative: 3 / (-2) = -1.5""")
        assert ok

    def test_domains(self: Self) -> None:
        """Check membership in numeric domains."""
        ok, _ = execute("""theorems:
  natural: 0 ∈ ℕ ∧ -1 ∉ ℕ
  integer: -2 ∈ ℤ ∧ 1/3 ∉ ℤ
  rational: 1/3 ∈ ℚ
  hierarchy: ℕ ⊂ ℤ ∧ ℤ ⊂ ℚ ∧ ℚ ⊂ ℝ
  arithmetic: ∀ ?n: Integer. ?n + 1 > ?n
  root: ∃ ?r: Real. ?r^2 = 2""")
        assert ok

    def test_integer_refutation(self: Self) -> None:
        """Refute an impossible integer equation."""
        ok, out = execute('theorems:\n  false_claim: ∃ ?x ∈ ℤ. ?x^2 = 2')
        assert not ok
        assert 'REFUTED' in out

    def test_empty(self: Self) -> None:
        """Handle empty sets and vacuous quantification."""
        assert execute("""theorems:
  empty: {} = ∅
  vacuous: ∀ ?x ∈ ∅. ?x ≠ ?x
  none: ¬(∃ ?x ∈ ∅. ?x = ?x)
  product_empty: {1,2} × ∅ = ∅""")[0]

    def test_sets(self: Self) -> None:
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
        assert ok
        assert 'sorted_values = {1, 2, 3}' in out

    def test_tuples(self: Self) -> None:
        """Preserve tuple order."""
        assert execute("""tuples:
  t: (1,2,3)
theorems:
  order: (1,2) ≠ (2,1)
  grouping: t ≠ ((1,2),3)
  product_order: {1,2} × {3} = {(1,3),(2,3)}""")[0]

    def test_graph(self: Self) -> None:
        """Inspect a function graph."""
        assert execute("""functions:
  f:
    domain: {1,2}
    codomain: {2,3}
    graph: {(1,2),(2,2)}
theorems:
  value: f(2) = 2
  range_check: range(f) = {2}
  codomain_check: range(f) ⊂ codomain(f)
  subset_image: image(f,{1}) = {2}""")[0]

    @pytest.mark.parametrize(
        'graph',
        [
            '{(1,1)}',
            '{(1,1),(1,2),(2,1)}',
            '{(1,1),(2,9)}',
            '{(1,1),(2,1),(3,1)}',
            '{1,2}',
        ],
    )
    def test_invalid_function(
        self: Self,
        graph: str,
    ) -> None:
        """
        Reject invalid function definitions.

        Parameters
        ----------
        graph : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(
                BASE
                + 'functions:\n  f:\n    domain: {1,2}\n    codomain: {1,2}\n    graph: '
                + graph,
            )

    def test_relations(self: Self) -> None:
        """Check finite relation properties."""
        assert execute("""binary_relations:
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

    @pytest.mark.parametrize(
        'bad',
        [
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
        ],
    )
    def test_invalid_expressions(
        self: Self,
        bad: str,
    ) -> None:
        """
        Reject malformed mathematical expressions.

        Parameters
        ----------
        bad : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(BASE + 'evaluate:\n  result: ' + bad)

    def test_import(self: Self) -> None:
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
            assert ok
            assert 'size = 2' in out

    def test_reject_false_premise(self: Self) -> None:
        """Reject a false mathematical premise."""
        with pytest.raises(ValueError, match='inconsistent'):
            execute('axioms:\n  bad: 1 + 1 = 3')

    def test_mixed_file(self: Self) -> None:
        """Evaluate mixed logical and mathematical declarations."""
        assert execute("""classes:
  - Person
instances:
  Ada: Person
theorems:
  horn: Person(Ada)
  numeric: 2 * 3 = 6""")[0]


# !SECTION
