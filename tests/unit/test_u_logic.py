"""
:mod:`tests.unit.test_u_logic` module.

Test typed Horn proof replay.

Notes
-----
Verify that replay checks variable bindings.
"""

from typing import Self

import pytest

from modellang_core.logic import Rule, close, opposite, verify

# SECTION: TESTS


class TestLogic:
    """Exercise typed Horn proof replay."""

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
