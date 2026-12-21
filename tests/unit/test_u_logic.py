"""Regression checks for typed Horn operations."""

from unittest import TestCase

from modellang_core.logic import Rule, close, opposite, verify


class LogicTests(TestCase):
    def test_replay_checks_bound_variables(self) -> None:
        premise = ('isa', 'A', 'Square')
        result = ('isa', 'A', 'Shape')
        facts = {premise: 'given'}
        rules = [Rule('shape', (('isa', '?x', 'Square'),), ('isa', '?x', 'Shape'))]
        proof, index = close(facts, rules)
        self.assertIn(result, index['isa'])
        verify(proof, facts, rules)
        proof[opposite(result)] = proof[result]
        with self.assertRaisesRegex(ValueError, 'invalid rule instance'):
            verify(proof, facts, rules)
