"""
:mod:`tests.unit.logic.test_u_horn` module.

Test line-oriented parsing, rendering, and typed Horn proof replay.

Notes
-----
Verify that replay checks variable bindings.
"""

from typing import Self

import pytest

from modellang_core.logic.horn import (
    Rule,
    close,
    legacy,
    opposite,
    render,
    trace,
    verify,
)
from tests.support import InvalidInputSuite

# SECTION: TESTS


class TestLogicSyntax:
    """Exercise statement parsing and rendering."""

    def test_unlisted_predicate(self: Self) -> None:
        """Render an unknown biology predicate as an ordinary relation."""
        assert (
            render(('StdBiology.unlisted', 'A', 'B')) == 'A has StdBiology.unlisted B'
        )


class TestProofReplay:
    """Exercise typed Horn proof replay."""

    def test_forged_premise(self: Self) -> None:
        """Reject a premise attributed to a different source."""
        premise = ('isa', 'A', 'Square')
        with pytest.raises(ValueError, match='invalid premise'):
            verify({premise: ('forged', ())}, {premise: 'given'}, [])

    def test_replay_checks_bound_variables(self: Self) -> None:
        """Verify bound variables during proof replay."""
        premise = ('isa', 'A', 'Square')
        result = ('isa', 'A', 'Shape')
        facts = {premise: 'given'}
        rules = [Rule('shape', (('isa', '?x', 'Square'),), ('isa', '?x', 'Shape'))]
        proof, index = close(facts, rules)
        assert result in index['isa']
        verify(proof, facts, rules)
        proof[opposite(result)] = proof[result]
        with pytest.raises(ValueError, match='invalid rule instance'):
            verify(proof, facts, rules)

    def test_shared_premise(self: Self) -> None:
        """Keep shared evidence once and omit unrelated derivations."""
        premise = ('isa', 'A', 'Square')
        facts = {premise: 'given', ('isa', 'B', 'Circle'): 'other'}
        goals = [('isa', 'A', 'Rectangle'), ('isa', 'A', 'Rhombus')]
        rules = [Rule(goal[2], (premise,), goal) for goal in goals]
        proof, _ = close(facts, rules)
        assert trace(proof, reversed(goals)) == [premise, *goals]


@InvalidInputSuite.cases(
    [
        ('', 'empty ontology'),
        ('not an ontology.', 'line 1: expected ontology'),
        ('ontology Test.\nrule broken.', 'line 2: expected NAME'),
    ],
)
class TestInvalidOntologies(InvalidInputSuite):
    """Diagnose missing headers and malformed rules at their source."""

    parse_input = staticmethod(legacy)


# !SECTION
