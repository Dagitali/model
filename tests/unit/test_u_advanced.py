"""
:mod:`tests.unit.test_u_advanced` module.

Test controlled English expressions and inconclusive comparisons.
"""

from collections.abc import Callable
from typing import Self
from unittest.mock import patch

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core import advanced

# SECTION: TESTS


class TestAdvancedExpressions:
    """Exercise advanced expressions."""

    def test_exclusive_choice(self: Self) -> None:
        """Exclude the joint case when translating an exclusive choice."""
        expression: Callable[[str, str, tuple[str, str]], str] = advanced.expression
        actual = expression('xor', 'Ada', ('A', 'B'))
        assert actual == '(A(Ada) ∨ B(Ada)) ∧ ¬(A(Ada) ∧ B(Ada))'

    def test_invalid_name(self: Self) -> None:
        """Reject a malformed ontology name before rendering the passage."""
        with pytest.raises(ValueError, match='invalid ontology name'):
            advanced.compile_passage('A.', name='two words')

    def test_plural_classes(self: Self) -> None:
        """Normalize plural endings while preserving invariant nouns."""
        concept: Callable[[str, bool], str] = advanced.concept
        for plural, expected in [
            ('parties', 'Party'),
            ('boxes', 'Box'),
            ('fish', 'Fish'),
        ]:
            assert concept(plural, True) == expected
        with pytest.raises(ValueError, match='empty class name'):
            concept('s', True)

    def test_timeout(self: Self) -> None:
        """Return the solver's reason and stop before claiming equivalence."""
        with (
            patch.object(z3.Solver, 'check', return_value=z3.unknown) as check,
            patch.object(z3.Solver, 'reason_unknown', return_value='timeout'),
        ):
            report = advanced.equivalent('A.', 'B.')
        check.assert_called_once()
        assert report == {
            'result': 'UNKNOWN',
            'reason': 'timeout',
            'checks': {'left': {'status': 'unknown'}},
        }


# !SECTION
