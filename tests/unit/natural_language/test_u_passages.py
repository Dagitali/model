"""
:mod:`tests.unit.natural_language.test_u_passages` module.

Test controlled English expressions and inconclusive comparisons.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.natural_language import passages

# SECTION: TESTS


class TestAdvancedExpressions:
    """Exercise advanced expressions."""

    def test_exclusive_choice(self: Self) -> None:
        """Exclude the joint case when translating an exclusive choice."""
        expression: Callable[[str, str, tuple[str, str]], str] = passages.expression
        actual = expression('xor', 'Ada', ('A', 'B'))
        assert actual == '(A(Ada) ∨ B(Ada)) ∧ ¬(A(Ada) ∧ B(Ada))'

    def test_invalid_name(self: Self) -> None:
        """Reject a malformed ontology name before rendering the passage."""
        with pytest.raises(ValueError, match='invalid ontology name'):
            passages.compile_passage('A.', name='two words')

    def test_plural_classes(self: Self) -> None:
        """Normalize plural endings while preserving invariant nouns."""
        concept: Callable[[str, bool], str] = passages.concept
        for plural, expected in [
            ('parties', 'Party'),
            ('boxes', 'Box'),
            ('fish', 'Fish'),
            ('mice', 'Mouse'),
            ('children', 'Child'),
            ('geese', 'Goose'),
            ('teeth', 'Tooth'),
            ('curious', 'Curious'),
        ]:
            assert concept(plural, True) == expected
        with pytest.raises(ValueError, match='empty class name'):
            concept('s', True)

    @pytest.mark.usefixtures('solver_timeout')
    def test_timeout(self: Self) -> None:
        """Return the solver's reason and stop before claiming equivalence."""
        report = passages.equivalent('A.', 'B.')
        assert report == {
            'result': 'UNKNOWN',
            'reason': 'timeout',
            'checks': {'left': {'status': 'unknown'}},
        }


# !SECTION
