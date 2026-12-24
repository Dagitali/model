"""
:mod:`tests.integration.test_i_chemistry` module.

Test molecular formulas and stoichiometry.

Notes
-----
Check the generated element table, grouped formulas and ambiguous balances.
"""

from fractions import Fraction as F
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Repl
from modellang_core.certificates import checked
from modellang_core.chemistry import (
    ELEMENTS,
    balance,
    composition,
    convert,
    molar_mass,
    stoich,
)
from tests.support.cli import invoke
from tools.build_chemistry import ontology

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / 'examples/sciences/chemistry.model'
SOURCE = EXAMPLE.read_text(encoding='utf8')
IRON = '4 Fe + 3 O2 -> 2 Fe2O3'


# !SECTION


# SECTION: TESTS


class TestFormula:
    """Check the parsing and arithmetic of chemical formulas."""

    def test_table(self: Self) -> None:
        """Compare the generated element table with the bundled ontology."""
        assert [item[0] for item in ELEMENTS.values()] == list(range(1, 119))
        assert len({item[1] for item in ELEMENTS.values()}) == 118
        assert sum(data[2] is not None for data in ELEMENTS.values()) == 84
        assert (
            ROOT / 'modellang_core/stdlib/chemistry.model'
        ).read_text() == ontology()

    def test_groups(self: Self) -> None:
        """Count atoms in nested groups."""
        assert composition('K4[ON(SO3)2]2') == {'K': 4, 'O': 14, 'N': 2, 'S': 4}
        assert composition('Ca(OH)₂') == {'Ca': 1, 'O': 2, 'H': 2}
        assert composition('CuSO4·5H2O') == {'Cu': 1, 'S': 1, 'O': 9, 'H': 10}
        assert composition('CH3COOH') == {'C': 2, 'H': 4, 'O': 2}

    def test_case(self: Self) -> None:
        """Respect case in element symbols."""
        assert composition('Co') == {'Co': 1}
        assert composition('CO') == {'C': 1, 'O': 1}

    @pytest.mark.parametrize(
        'text',
        (
            '',
            'Xx',
            'co',
            '2H2O',
            'H0',
            'H02',
            'H2 O',
            '()',
            'H(OH]',
            '(OH',
            'Li+',
            'O·',
            'H2O.2H2O',
            'H9999999',
            '2',
            'H\nO',
            'C' + '()' * 170,
        ),
    )
    def test_malformed(
        self: Self,
        text: str,
    ) -> None:
        """
        Reject malformed chemical formulas.

        Parameters
        ----------
        text : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            composition(text)

    def test_mass(self: Self) -> None:
        """Compute a molar mass."""
        assert molar_mass('H₂O') == F('18.015')
        assert molar_mass('CO2') == F('44.009')
        assert molar_mass('Ca(OH)2') == F('74.092')

    def test_missing(self: Self) -> None:
        """Handle missing atomic weights."""
        assert composition('Og') == {'Og': 1}
        with pytest.raises(ValueError, match='no standard atomic weight'):
            molar_mass('Og')
        assert convert('1', 'mol', 'Og', 'mmol') == 1000

    def test_conversion(self: Self) -> None:
        """Convert between mass and amount."""
        assert convert('36.03', 'g', 'H2O', 'mol') == 2
        assert convert('18.015', 'mg', 'H2O', 'mmol') == 1
        assert convert('1/2', 'mol', 'H2O', 'kg') == F('0.0090075')
        for number, unit in [('-1', 'mol'), ('2', 'm'), ('1', 'kg/s')]:
            with pytest.raises(ValueError):
                convert(number, unit, 'H2O', 'g')

    def test_balancing(self: Self) -> None:
        """Balance element counts across a reaction."""
        assert balance('Fe + O₂ → Fe₂O₃') == IRON
        assert balance('Al + O2 -> Al2O3') == '4 Al + 3 O2 -> 2 Al2O3'
        assert balance('CaCO3 -> CaO + CO2') == ('CaCO3 -> CaO + CO2')
        assert balance('CuSO4·5H2O -> CuSO4 + H2O') == 'CuSO4·5H2O -> CuSO4 + 5 H2O'

    @pytest.mark.parametrize(
        'equation',
        (
            'Fe + O2 -> FeO + Fe2O3',
            'Fe -> O2',
            '2 Fe + O2 -> FeO',
            'Fe + O2 -> Fe + FeO',
            'CaO -> CaCO3 + CO2',
            'C + -> CO2',
            'C -> O2 -> CO2',
        ),
    )
    def test_no_unique_balance(
        self: Self,
        equation: str,
    ) -> None:
        """
        Handle reactions without a unique balance.

        Parameters
        ----------
        equation : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            balance(equation)

    def test_stoichiometry(self: Self) -> None:
        """Calculate product quantities."""
        assert stoich('3', 'mol', 'O2', 'mol', 'Fe2O3', IRON) == 2
        assert stoich('4', 'mol', 'Fe', 'g', 'Fe2O3', IRON) == F('319.374')
        assert stoich('55.845', 'g', 'Fe', 'mmol', 'Fe2O3', IRON) == 500
        with pytest.raises(ValueError, match='unbalanced'):
            stoich('1', 'mol', 'Fe', 'g', 'Fe2O3', 'Fe + O2 -> Fe2O3')
        with pytest.raises(ValueError, match='reactant'):
            stoich('1', 'mol', 'Fe2O3', 'g', 'Fe', IRON)


class TestIntegration:
    """Check chemistry declarations across the parser and user interfaces."""

    def test_example(self: Self) -> None:
        """Run the chemistry example."""
        code, out, err = invoke('run', str(EXAMPLE))
        assert (code, err) == (0, '')
        assert out.count('PROVED goal') == 7
        assert 'oxide_amount · 2 mol of Fe2O3' in out
        assert 'StdChemistry.Hydrogen\nStdChemistry.Oxygen\n(2 rows)' in out

    def test_standalone_block(self: Self) -> None:
        """Check a standalone chemistry block."""
        source = (
            'ontology: Batch\nversion: 1\nchemistry:\n  formulas:\n    Calcite: CaCO3\n'
        )
        assert 'Ca=1, C=1, O=3' in invoke('check', '-', source=source)[1]

    def test_rejected_edit(self: Self) -> None:
        """Preserve the workspace after an invalid edit."""
        repl = Repl(EXAMPLE)
        with pytest.raises(ValueError, match='unbalanced equation'):
            for line in [
                ':replace',
                *SOURCE.replace('4 Fe +', '2 Fe +').splitlines(),
                ':end',
            ]:
                repl.feed(line)
        assert repl.source == SOURCE

    def test_formula_conflict(self: Self) -> None:
        """Detect conflicting compound formulas."""
        with pytest.raises(ValueError):
            checked(
                SOURCE.replace('facts:', 'facts:\n  - Water has_a chem.atomCount 4'),
                EXAMPLE,
            )

    def test_repl(self: Self) -> None:
        """Exercise chemistry in the REPL."""
        code, out, err = invoke(
            source=(ROOT / 'examples/repl/chemistry.repl').read_text(encoding='utf8'),
        )
        assert (code, err) == (0, '')
        for snippet in (
            'Ca=1, O=2, H=2',
            '18.015 g/mol',
            '≈ 2 mol',
            'BALANCED · Fe=4, O=6',
            '2 mol of Fe2O3',
        ):
            assert snippet in out

    def test_cli(self: Self) -> None:
        """Run chemistry commands."""
        assert invoke('chemistry', 'balance', 'Fe + O2 -> Fe2O3') == (
            0,
            IRON + '\n',
            '',
        )
        code, out, err = invoke('chemistry', 'check', 'Fe + O2 -> Fe2O3')
        assert (code, out) == (1, '')
        assert 'O 2 → 3' in err
        assert (
            'VALUE UNIT of FORMULA to UNIT'
            in invoke(
                'chemistry',
                'convert',
                '--help',
            )[1]
        )
        assert invoke(
            'chemistry',
            'convert',
            '36.03',
            'g',
            'of',
            'H2O',
            'to',
            'mol',
        ) == (0, '≈ 2 mol\n', '')

    def test_single_valued_attributes(self: Self) -> None:
        """Enforce single-valued attributes."""
        source = """ontology: Book
version: 1
classes:
  - Item
attributes:
  count:
    domain: Item
    range: Natural
    cardinality: 0..1
facts:
  - A is_a Item
  - B is_a Item
  - A has_a count 3
prove:
  - A has_a count 4
  - B has_a count 4
"""
        status, out, err = invoke('prove', '-', source=source)
        assert (status, err) == (1, '')
        assert 'DISPROVED goal Book.A' in out
        assert 'UNKNOWN goal Book.B' in out


# !SECTION
