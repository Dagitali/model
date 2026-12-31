"""
:mod:`tests.meta.repository.test_m_advanced_logics` module.

Replay published examples and check the boundaries of each experiment.
"""

import doctest
from itertools import permutations, product
from pathlib import Path
from typing import Self

import pytest

from tools.prototype_defeasible import conclude
from tools.prototype_deontic import duty
from tools.prototype_description import classify
from tools.prototype_temporal import response

# SECTION: TESTS


class TestAdvancedLogics:
    """Exercise the source-only prototypes independently."""

    def test_defaults(self: Self) -> None:
        """Block ties regardless of input order and honor strict facts."""
        rules = [('A', 1, True), ('B', 1, False), ('C', 2, True)]
        for order in permutations(rules):
            assert conclude({'A', 'B'}, order) == 'conflict'
            assert conclude({'A', 'B', 'C'}, order) == 'supported'
            assert conclude({'A', 'B'}, order, strict=False) == 'opposed'
        with pytest.raises(ValueError, match='priority'):
            conclude({'A'}, [('A', True, False)])

    def test_description(self: Self) -> None:
        """Close cyclic inclusions and require a matching directed edge."""
        facts = {('Lee', 'Student')}
        inclusions = {('Student', 'Learner'), ('Learner', 'Student')}
        edges = {('Jo', 'helps', 'Lee'), ('Sam', 'helps', 'Jo')}
        rules = {('helps', 'Learner', 'Tutor'), ('helps', 'Tutor', 'Mentor')}
        expected = facts | {('Lee', 'Learner'), ('Jo', 'Tutor'), ('Sam', 'Mentor')}
        assert classify(facts, inclusions, edges, rules) == expected
        assert classify(expected, inclusions, edges, rules) == expected
        assert classify(facts, inclusions, {('Lee', 'helps', 'Jo')}, rules) == (
            facts | {('Lee', 'Learner')}
        )

    def test_duty(self: Self) -> None:
        """Reject vacuous obligations and distinguish permission from duty."""
        with pytest.raises(ValueError, match='ideal world'):
            duty({})
        assert duty({'A': True, 'B': False}) == 'optional'

    def test_examples(self: Self) -> None:
        """Run the published examples against the source tools."""
        guide = Path(__file__).resolve().parents[3] / 'docs/logic/advanced.md'
        result = doctest.testfile(str(guide), module_relative=False, encoding='utf-8')
        assert result.attempted and not result.failed

    def test_temporal(self: Self) -> None:
        """Compare every short trace with the direct suffix definition."""
        observations = list(product((False, True), repeat=2))
        for size in range(1, 5):
            for trace in product(observations, repeat=size):
                first = next(
                    (
                        i
                        for i, (trigger, _) in enumerate(trace)
                        if trigger and not any(reply for _, reply in trace[i:])
                    ),
                    None,
                )
                verdict = 'satisfied' if first is None else 'violated'
                assert response(trace, complete=True) == (verdict, first)
                assert response(trace, complete=False) == ('pending', first)
        with pytest.raises(ValueError, match='nonempty'):
            response([], complete=True)


# !SECTION
