"""
:mod:`tests.unit.test_u_parsing` module.

Check shared token handling and grammar-specific expression grouping.
"""

from typing import Self

import pytest

from modellang_core.interop.lean import Reader
from modellang_core.language.resolution import Module
from modellang_core.logic.formulas import Parser
from modellang_core.logic.modal import parse_formula
from modellang_core.math.expressions import Expression

# SECTION: TESTS


class TestExpressionParser:
    """Exercise each grammar through its concrete parser."""

    # SECTION: FIXTURES

    @pytest.fixture
    def scope(self: Self) -> Module:
        """
        Create a declaration-free scope for numeric expressions.

        Returns
        -------
        Module
            An empty ontology with no imported names.
        """
        return Module('Test', ('Test', {}, [], []), '')

    # !SECTION

    # SECTION: TESTS

    def test_formula(
        self: Self,
        scope: Module,
    ) -> None:
        """
        Bind conjunction more tightly than implication.

        Parameters
        ----------
        scope : Module
            Empty ontology for the parser.
        """
        assert Parser('1 = 1 implies 2 = 2 and 3 = 3', scope, {}).parse() == (
            '⇒',
            ('=', '1', '1'),
            ('∧', ('=', '2', '2'), ('=', '3', '3')),
        )

    def test_lean(self: Self) -> None:
        """Keep Lean conjunction right-associative and reject chains."""
        assert Reader('A ∧ B ∧ C', set(), {'A', 'B', 'C'}, []).read() == '(A ∧ (B ∧ C))'
        with pytest.raises(ValueError, match='parenthesize chained comparisons'):
            Reader('1 < 2 < 3', set(), set(), []).read()

    def test_lookahead(
        self: Self,
        scope: Module,
    ) -> None:
        """
        Keep the cursor unchanged after a delimiter mismatch.

        Parameters
        ----------
        scope : Module
            Empty ontology for the parser.
        """
        parser = Expression(' 2 ** 3 ^ 4 ', scope)
        assert parser.peek(1) == '**'
        assert parser.peek(5) == ''
        with pytest.raises(ValueError, match=r'expected \), found 2'):
            parser.take(')')
        assert parser.parse() == (
            '^',
            ('literal', '2'),
            ('^', ('literal', '3'), ('literal', '4')),
        )

    def test_modal(self: Self) -> None:
        """Keep modal conjunction left-associative under symbolic aliases."""
        assert parse_formula('A & B & C') == (
            '∧',
            ('∧', ('atom', 'A'), ('atom', 'B')),
            ('atom', 'C'),
        )

    @pytest.mark.parametrize(
        ('source', 'message'),
        [
            ('A @ $', 'invalid modal expression A @ $'),
            ('A ->', 'incomplete modal expression A ->'),
            ('A B', 'unexpected token in A B'),
        ],
    )
    def test_modal_diagnostic(
        self: Self,
        source: str,
        message: str,
    ) -> None:
        """
        Preserve full input in modal diagnostics.

        Parameters
        ----------
        source : str
            Invalid expression.
        message : str
            Expected diagnostic.
        """
        with pytest.raises(ValueError) as error:
            parse_formula(source)
        assert str(error.value) == message

    # !SECTION


# !SECTION
