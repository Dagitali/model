"""
:mod:`tests.unit.science.test_u_chemistry` module.

Test chemical formulas, unit conversions, and reaction stoichiometry.
"""

from collections import Counter
from collections.abc import Callable
from fractions import Fraction
from typing import Self

import pytest

from modellang_core.science import chemistry
from tests.support import InvalidInputSuite

# SECTION: CONSTANTS


composition: Callable[[str], Counter[str]] = chemistry.composition
molar_mass: Callable[[str], Fraction] = chemistry.molar_mass
balance: Callable[[str], str] = chemistry.balance
convert: Callable[[str, str, str, str], Fraction] = chemistry.convert
stoich: Callable[[str, str, str, str, str, str], Fraction] = chemistry.stoich
IRON = '4 Fe + 3 O2 -> 2 Fe2O3'


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('', '1 to 256 characters'),
        ('Xx', 'invalid formula token'),
        ('co', 'invalid formula token'),
        ('2H2O', 'invalid formula token'),
        ('H0', 'counts must be positive integers'),
        ('H02', 'counts must be positive integers'),
        ('H2 O', 'invalid formula token'),
        ('(' * 13 + 'H' + ')' * 13, 'too many nested groups'),
        ('(H100000)10001', 'atom count too large'),
        ('()', 'empty or mismatched formula group'),
        ('H(OH]', 'empty or mismatched formula group'),
        ('(OH', 'unclosed group'),
        ('Li+', 'invalid formula token'),
        ('O·', 'empty formula component'),
        ('H2O.2H2O', 'invalid formula token'),
        ('H9999999', 'at most six digits'),
        ('2', 'invalid formula token'),
        ('H\nO', 'invalid formula token'),
        ('C' + '()' * 170, '1 to 256 characters'),
    ],
)
class TestInvalidFormulas(InvalidInputSuite):
    """Reject malformed chemical formulas."""

    parse_input = staticmethod(composition)


@InvalidInputSuite.cases(
    [
        ('Fe + O2 -> FeO + Fe2O3', 'no unique coefficient ratio'),
        ('H' * 2049, 'equation too long'),
        (' + '.join(f'H{n}' for n in range(1, 33)) + ' -> O', 'too many species'),
        ('Fe -> O2', 'no nonzero balance'),
        ('2 Fe + O2 -> FeO', 'omit coefficients'),
        ('Fe + O2 -> Fe + FeO', 'repeated species Fe'),
        ('CaO -> CaCO3 + CO2', 'no strictly positive balance'),
        ('C + -> CO2', 'expected a chemical formula'),
        ('C -> O2 -> CO2', 'expected one reaction arrow'),
    ],
)
class TestInvalidBalances(InvalidInputSuite):
    """Handle reactions without a unique balance."""

    parse_input = staticmethod(balance)


class TestChemicalComposition:
    """Check the parsing and arithmetic of chemical formulas."""

    def test_balancing(self: Self) -> None:
        """Balance element counts across a reaction."""
        assert balance('Fe + O₂ → Fe₂O₃') == IRON
        assert balance('Al + O2 -> Al2O3') == '4 Al + 3 O2 -> 2 Al2O3'
        assert balance('CaCO3 -> CaO + CO2') == 'CaCO3 -> CaO + CO2'
        assert balance('CuSO4·5H2O -> CuSO4 + H2O') == 'CuSO4·5H2O -> CuSO4 + 5 H2O'

    def test_case(self: Self) -> None:
        """Respect case in element symbols."""
        assert composition('Co') == {'Co': 1}
        assert composition('CO') == {'C': 1, 'O': 1}

    def test_conversion(self: Self) -> None:
        """Convert between mass and amount."""
        assert convert('36.03', 'g', 'H2O', 'mol') == 2
        assert convert('18.015', 'mg', 'H2O', 'mmol') == 1
        assert convert('1/2', 'mol', 'H2O', 'kg') == Fraction('0.0090075')

    def test_groups(self: Self) -> None:
        """Apply multipliers to each element in nested groups and hydrates."""
        assert composition('K4[ON(SO3)2]2') == {'K': 4, 'O': 14, 'N': 2, 'S': 4}
        for formula in ('Ca(OH)2', 'Ca(OH)₂'):
            assert composition(formula) == {'Ca': 1, 'O': 2, 'H': 2}, formula
        assert composition('CuSO4·5H2O') == {'Cu': 1, 'S': 1, 'O': 9, 'H': 10}
        assert composition('CH3COOH') == {'C': 2, 'H': 4, 'O': 2}

    def test_invalid_conversion(self: Self) -> None:
        """Reject negative amounts and units outside mass and amount."""
        for unit in ('mol', 'mg'):
            with pytest.raises(ValueError, match='cannot be negative'):
                convert('-1', unit, 'H2O', 'g')
        for unit in ('m', 'kg/s'):
            with pytest.raises(ValueError, match='expected an SI mass or amount'):
                convert('2', unit, 'H2O', 'g')

    def test_mass(self: Self) -> None:
        """Compute a molar mass."""
        assert molar_mass('H₂O') == Fraction('18.015')
        assert molar_mass('CO2') == Fraction('44.009')
        assert molar_mass('Ca(OH)2') == Fraction('74.092')

    def test_missing(self: Self) -> None:
        """Handle missing atomic weights."""
        assert composition('Og') == {'Og': 1}
        with pytest.raises(ValueError, match='no standard atomic weight'):
            molar_mass('Og')
        assert convert('1', 'mol', 'Og', 'mmol') == 1000

    def test_stoichiometry(self: Self) -> None:
        """Calculate product quantities."""
        assert stoich('3', 'mol', 'O2', 'mol', 'Fe2O3', IRON) == 2
        assert stoich('4', 'mol', 'Fe', 'g', 'Fe2O3', IRON) == Fraction('319.374')
        assert stoich('55.845', 'g', 'Fe', 'mmol', 'Fe2O3', IRON) == 500
        with pytest.raises(ValueError, match='unbalanced'):
            stoich('1', 'mol', 'Fe', 'g', 'Fe2O3', 'Fe + O2 -> Fe2O3')
        with pytest.raises(ValueError, match='reactant'):
            stoich('1', 'mol', 'Fe2O3', 'g', 'Fe', IRON)


# !SECTION
