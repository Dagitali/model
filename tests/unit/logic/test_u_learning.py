"""
:mod:`tests.unit.logic.test_u_learning` module.

Test assumption markers and learning requests.
"""

from collections.abc import Callable, Iterator
from copy import deepcopy
from typing import Self

import pytest

from modellang_core.language.syntax import Facts
from modellang_core.logic import learning
from modellang_core.logic.horn import Program, ProofRequest, Rule

# SECTION: TESTS


class TestAssumptionMarkers:
    """Exercise assumption markers."""

    def test_numbered_premises(self: Self) -> None:
        """Preserve line and assumption numbers when reading a fact."""
        assumptions: Callable[[str], Iterator[tuple[int, str, str]]] = (
            learning.assumptions
        )
        rule = '?x is_a Square ⇒ ?x is_a Rectangle'
        text = f"""facts:
  - Tile is_a Square  # MODEL assumption 12
rules:
  assumption_13:   {rule}  # MODEL assumption 13
  assumption_14: {rule}  # MODEL assumption 15"""
        assert list(assumptions(text)) == [
            (2, '12', 'Tile is_a Square'),
            (4, '13', rule),
        ]


class TestLearningRequests:
    """Distinguish theorem goals from projected queries."""

    def test_empty_premises(self: Self) -> None:
        """Diagnose the conclusion even when the theorem has no premises."""
        program: Program = ('Example', {}, [], [])
        theorem = Rule('square', (), ('isa', 'Tile', 'Square'))
        request: ProofRequest = ('theorem', theorem)
        assert learning.diagnose(program, request) == (
            'No matching rule concludes Tile is_a Square.'
        )
        assert not list(learning.propose(program, request))

    def test_local_premise(self: Self) -> None:
        """Suggest a local fact for a rule in the active namespace."""
        facts = Facts()
        facts.schema = {'namespace': 'Demo'}
        rule = Rule(
            'Demo.identify',
            (('Demo.sides', '?x', '4'),),
            ('isa', '?x', 'Demo.Square'),
        )
        program: Program = ('Demo', facts, [rule], [])
        goal = ('isa', 'Demo.Tile', 'Demo.Square')
        before = deepcopy(program)
        (proposal,) = learning.propose(program, ('prove', goal))
        assert proposal.statement == 'Tile has_a sides 4'
        assert program == before
        assert facts.schema == {'namespace': 'Demo'}

    def test_query(self: Self) -> None:
        """Reject projected rows as learning goals."""
        with pytest.raises(ValueError, match='expected a proof request'):
            learning.diagnose(('Example', {}, [], []), ('select', (('?x',), ())))


# !SECTION
