"""
:mod:`tests.unit.logic.test_u_truth_tables` module.

Verify Boolean truth functions and classifications.
"""

from itertools import product
from typing import Any, Self

import pytest

from modellang_core.language.syntax import Facts
from modellang_core.language.validation import checked_file
from modellang_core.logic.truth_tables import analyze, truth_table
from tests import EXAMPLES

# SECTION: CONSTANTS

EXAMPLE = EXAMPLES / 'logic/propositions.model'

# Index by the four output bits for FF, FT, TF, and TT, most significant first.
FUNCTIONS = (
    'false',
    'P ∧ Q',
    'P ∧ ¬Q',
    'P',
    '¬P ∧ Q',
    'Q',
    'P xor Q',
    'P ∨ Q',
    '¬(P ∨ Q)',
    'P iff Q',
    '¬Q',
    'Q → P',
    '¬P',
    'P → Q',
    '¬(P ∧ Q)',
    'true',
)

# !SECTION


# SECTION: TESTS


class TestTruthTables:
    """Check classifications across the complete assignment space."""

    # SECTION: FIXTURES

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

    # !SECTION

    # SECTION: TESTS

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

    @pytest.mark.parametrize('mask', range(16), ids=FUNCTIONS)
    def test_boolean_functions(
        self: Self,
        facts: Facts,
        mask: int,
    ) -> None:
        """
        Compare every binary truth vector and both forms against its bits.

        Parameters
        ----------
        facts : Facts
            Checked declarations for both variables.
        mask : int
            Expected output bits in false-first assignment order.
        """
        expression = FUNCTIONS[mask]
        result = analyze(facts, expression, cnf=True, dnf=True, max_rows=4)
        assert result['valid'] is (mask == 15)
        assert result['satisfiable'] is (mask != 0)
        for formula in (expression, result['cnf'], result['dnf']):
            table = truth_table(facts, formula)
            outputs = {row[:-1]: row[-1] for row in table['rows']}
            for index, (p, q) in enumerate(product((False, True), repeat=2)):
                values = {'P': p, 'Q': q}
                key = tuple(values[name] for name in table['variables'])
                assert outputs[key] is bool(mask & (8 >> index))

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

    def test_equivalence(
        self: Self,
        facts: Facts,
    ) -> None:
        """
        Check every pair against independent truth vectors.

        Parameters
        ----------
        facts : Facts
            Declarations shared by the two formulas.
        """
        for left, right in product(range(16), repeat=2):
            result = analyze(facts, FUNCTIONS[left], equivalent_to=FUNCTIONS[right])
            assert result['equivalent'] is (left == right)
            if left == right:
                assert 'counterexample' not in result
            else:
                witness = result['counterexample']
                index = 2 * witness.get('P', False) + witness.get('Q', False)
                assert (left ^ right) & (8 >> index)

    @pytest.mark.parametrize('limit', [True, 1.5, float('nan')])
    def test_invalid_limits(
        self: Self,
        facts: Facts,
        limit: Any,
    ) -> None:
        """
        Validate budgets even for a constant or a single term.

        Parameters
        ----------
        facts : Facts
            Validated propositional declarations.
        limit : object
            Invalid runtime input for an integer budget.
        """
        with pytest.raises(ValueError, match='--max-rows must be a positive integer'):
            truth_table(facts, 'true', max_rows=limit)
        with pytest.raises(ValueError, match='--max-terms must be a positive integer'):
            analyze(facts, 'P', cnf=True, max_terms=limit)

    # !SECTION


# !SECTION
