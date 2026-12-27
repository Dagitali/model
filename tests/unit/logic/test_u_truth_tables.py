"""
:mod:`tests.unit.logic.test_u_truth_tables` module.

Verify Boolean truth functions and classifications.
"""

from typing import Self

import pytest

from modellang_core.logic.truth_tables import truth_table
from modellang_core.syntax import Facts
from modellang_core.validation import checked_file
from tests import EXAMPLES

# SECTION: CONSTANTS

EXAMPLE = EXAMPLES / 'logic/propositions.model'

# !SECTION

# SECTION: TESTS


class TestTruthTables:
    """Check classifications across the complete assignment space."""

    @pytest.fixture
    def facts(self: Self) -> Facts:
        """
        Provide an ontology whose premises entail both variables.

        Returns
        -------
        Facts
            Validated declarations for P and Q.
        """
        facts = checked_file(EXAMPLE)[1]
        assert isinstance(facts, Facts)
        return facts

    @pytest.mark.parametrize(
        ('expression', 'results'),
        [
            ('P ∧ Q', [False, False, False, True]),
            ('P or Q', [False, True, True, True]),
            ('P xor Q', [False, True, True, False]),
            ('P → Q', [True, True, False, True]),
            ('P iff Q', [True, False, False, True]),
        ],
    )
    def test_binary(
        self: Self,
        facts: Facts,
        expression: str,
        results: list[bool],
    ) -> None:
        """
        Compare every row with the classical two-input truth functions.

        Parameters
        ----------
        facts : Facts
            Checked example declarations.
        expression : str
            Formula over two propositions.
        results : list of bool
            Expected column in false-first order.
        """
        table = truth_table(facts, expression, max_rows=4)
        assert table['classification'] == 'contingency'
        assert [row[-1] for row in table['rows']] == results

    @pytest.mark.parametrize(
        ('expression', 'classification', 'rows'),
        [
            ('true', 'tautology', [(True,)]),
            ('false', 'contradiction', [(False,)]),
            ('P or not P', 'tautology', [(False, True), (True, True)]),
            ('P ∧ ¬P', 'contradiction', [(False, False), (True, False)]),
            ('P xor false', 'contingency', [(False, False), (True, True)]),
        ],
    )
    def test_classification(
        self: Self,
        facts: Facts,
        expression: str,
        classification: str,
        rows: list[tuple[bool, ...]],
    ) -> None:
        """
        Count repeated symbols once and omit unused declarations.

        Parameters
        ----------
        facts : Facts
            Checked example declarations.
        expression : str
            Constant or single-variable formula.
        classification : str
            Expected classification.
        rows : list of tuple
            Expected inputs and results.
        """
        table = truth_table(facts, expression, max_rows=len(rows))
        assert table['classification'] == classification
        assert table['rows'] == rows


# !SECTION
