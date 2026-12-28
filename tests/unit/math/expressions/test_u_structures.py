"""
:mod:`tests.unit.math.expressions.test_u_structures` module.

Test finite sets, tuples, functions, and relations.
"""

from typing import Self

from tests.support import InvalidInputSuite

from . import BASE, run_math

# SECTION: TESTS


class TestStructures:
    """Check finite operations and table lookups."""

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


# !SECTION
