"""
:mod:`tests.unit.test_u_logic` module.

Test line-oriented parsing, rendering and typed Horn proof replay.

Notes
-----
Verify that replay checks variable bindings.
"""

from typing import Self

import pytest

from modellang_core.logic import Rule, close, legacy, opposite, render, verify

# SECTION: TESTS


class TestLogicSyntax:
    """Exercise statement parsing and rendering."""

    @pytest.mark.parametrize(
        ('source', 'message'),
        [
            ('', 'empty ontology'),
            ('not an ontology.', 'line 1: expected ontology'),
            ('ontology Test.\nrule broken.', 'line 2: expected NAME'),
        ],
    )
    def test_invalid_ontology(
        self: Self,
        source: str,
        message: str,
    ) -> None:
        """
        Diagnose missing headers and malformed rules at their source.

        Parameters
        ----------
        source : str
            Invalid period-terminated input.
        message : str
            Expected diagnostic and line number when available.
        """
        with pytest.raises(ValueError, match=message):
            legacy(source)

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


# !SECTION
