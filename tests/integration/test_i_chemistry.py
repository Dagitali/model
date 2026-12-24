"""
:mod:`tests.integration.test_i_chemistry` module.

Test molecular formulas and stoichiometry.

Notes
-----
Check the generated element table, grouped formulas and ambiguous balances.
"""

from fractions import Fraction as F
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
from tests import EXAMPLES, ROOT
from tests.support import InvalidInputSuite
from tests.support.cli import cli_output, invoke
from tests.support.repl import run_script
from tools.build_chemistry import ontology

# SECTION: CONSTANTS


EXAMPLE = EXAMPLES / 'sciences/chemistry.model'
SOURCE = EXAMPLE.read_text(encoding='utf8')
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


class TestFormula:
    """Check the parsing and arithmetic of chemical formulas."""

    def test_table(self: Self) -> None:
        """Compare the generated element table with the bundled ontology."""
        assert [item[0] for item in ELEMENTS.values()] == list(range(1, 119))
        assert len({item[1] for item in ELEMENTS.values()}) == 118
        assert sum(data[2] is not None for data in ELEMENTS.values()) == 84
        assert (ROOT / 'modellang_core/stdlib/chemistry.model').read_text(
            encoding='utf-8',
        ) == ontology()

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
        out = cli_output('run', EXAMPLE)
        assert out.count('PROVED goal') == 7
        assert 'oxide_amount · 2 mol of Fe2O3' in out
        assert 'StdChemistry.Hydrogen\nStdChemistry.Oxygen\n(2 rows)' in out

    def test_standalone_block(self: Self) -> None:
        """Check a standalone chemistry block."""
        source = (
            'ontology: Batch\nversion: 1\nchemistry:\n  formulas:\n    Calcite: CaCO3\n'
        )
        assert 'Ca=1, C=1, O=3' in cli_output('check', '-', source=source)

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
        out = run_script('chemistry')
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
        reaction = 'Fe + O2 -> Fe2O3'
        assert cli_output('chemistry', 'balance', reaction) == IRON + '\n'
        code, out, err = invoke('chemistry', 'check', reaction)
        assert (code, out) == (1, '')
        assert 'O 2 → 3' in err
        help_text = cli_output('chemistry', 'convert', '--help')
        assert 'VALUE UNIT of FORMULA to UNIT' in help_text
        args = ('36.03', 'g', 'of', 'H2O', 'to', 'mol')
        assert cli_output('chemistry', 'convert', *args) == '≈ 2 mol\n'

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
