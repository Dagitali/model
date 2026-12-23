"""
:mod:`tests.test_chemistry` module.

Test molecular formulas and stoichiometry.

Notes
-----
Check the generated element table, grouped formulas and ambiguous balances.
"""

from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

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
from tests.test_release import invoke
from tools.build_chemistry import ontology

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'examples/sciences/chemistry.model'
SOURCE = EXAMPLE.read_text(encoding='utf8')
IRON = '4 Fe + 3 O2 -> 2 Fe2O3'


# !SECTION


# SECTION: TESTS


class FormulaTests(TestCase):
    """Check the parsing and arithmetic of chemical formulas."""

    def test_table(self):
        """Compare the generated element table with the bundled ontology."""
        self.assertEqual([item[0] for item in ELEMENTS.values()], list(range(1, 119)))
        self.assertEqual(len({item[1] for item in ELEMENTS.values()}), 118)
        self.assertEqual(sum(data[2] is not None for data in ELEMENTS.values()), 84)
        self.assertEqual(
            (ROOT / 'modellang_core/stdlib/chemistry.model').read_text(),
            ontology(),
        )

    def test_groups(self):
        """Count atoms in nested groups."""
        self.assertEqual(
            composition('K4[ON(SO3)2]2'),
            {'K': 4, 'O': 14, 'N': 2, 'S': 4},
        )
        self.assertEqual(composition('Ca(OH)₂'), {'Ca': 1, 'O': 2, 'H': 2})
        self.assertEqual(composition('CuSO4·5H2O'), {'Cu': 1, 'S': 1, 'O': 9, 'H': 10})
        self.assertEqual(composition('CH3COOH'), {'C': 2, 'H': 4, 'O': 2})

    def test_case(self):
        """Respect case in element symbols."""
        self.assertEqual(composition('Co'), {'Co': 1})
        self.assertEqual(composition('CO'), {'C': 1, 'O': 1})

    def test_malformed(self):
        """Reject malformed chemical formulas."""
        for text in (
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
        ):
            with self.subTest(formula=text), self.assertRaises(ValueError):
                composition(text)

    def test_mass(self):
        """Compute a molar mass."""
        self.assertEqual(molar_mass('H₂O'), F('18.015'))
        self.assertEqual(molar_mass('CO2'), F('44.009'))
        self.assertEqual(molar_mass('Ca(OH)2'), F('74.092'))

    def test_missing(self):
        """Handle missing atomic weights."""
        self.assertEqual(composition('Og'), {'Og': 1})
        with self.assertRaisesRegex(ValueError, 'no standard atomic weight'):
            molar_mass('Og')
        self.assertEqual(convert('1', 'mol', 'Og', 'mmol'), 1000)

    def test_conversion(self):
        """Convert between mass and amount."""
        self.assertEqual(convert('36.03', 'g', 'H2O', 'mol'), 2)
        self.assertEqual(convert('18.015', 'mg', 'H2O', 'mmol'), 1)
        self.assertEqual(convert('1/2', 'mol', 'H2O', 'kg'), F('0.0090075'))
        for number, unit in [('-1', 'mol'), ('2', 'm'), ('1', 'kg/s')]:
            with self.assertRaises(ValueError):
                convert(number, unit, 'H2O', 'g')

    def test_balancing(self):
        """Balance element counts across a reaction."""
        self.assertEqual(balance('Fe + O₂ → Fe₂O₃'), IRON)
        self.assertEqual(balance('Al + O2 -> Al2O3'), '4 Al + 3 O2 -> 2 Al2O3')
        self.assertEqual(balance('CaCO3 -> CaO + CO2'), 'CaCO3 -> CaO + CO2')
        self.assertEqual(
            balance('CuSO4·5H2O -> CuSO4 + H2O'),
            'CuSO4·5H2O -> CuSO4 + 5 H2O',
        )

    def test_no_unique_balance(self):
        """Handle reactions without a unique balance."""
        for equation in (
            'Fe + O2 -> FeO + Fe2O3',
            'Fe -> O2',
            '2 Fe + O2 -> FeO',
            'Fe + O2 -> Fe + FeO',
            'CaO -> CaCO3 + CO2',
            'C + -> CO2',
            'C -> O2 -> CO2',
        ):
            with self.subTest(equation=equation), self.assertRaises(ValueError):
                balance(equation)

    def test_stoichiometry(self):
        """Calculate product quantities."""
        self.assertEqual(stoich('3', 'mol', 'O2', 'mol', 'Fe2O3', IRON), 2)
        self.assertEqual(stoich('4', 'mol', 'Fe', 'g', 'Fe2O3', IRON), F('319.374'))
        self.assertEqual(stoich('55.845', 'g', 'Fe', 'mmol', 'Fe2O3', IRON), 500)
        with self.assertRaisesRegex(ValueError, 'unbalanced'):
            stoich('1', 'mol', 'Fe', 'g', 'Fe2O3', 'Fe + O2 -> Fe2O3')
        with self.assertRaisesRegex(ValueError, 'reactant'):
            stoich('1', 'mol', 'Fe2O3', 'g', 'Fe', IRON)


class IntegrationTests(TestCase):
    """Check chemistry declarations across the parser and user interfaces."""

    def test_example(self):
        """Run the chemistry example."""
        code, out, err = invoke('run', str(EXAMPLE))
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out.count('PROVED goal'), 7)
        self.assertIn('oxide_amount · 2 mol of Fe2O3', out)
        self.assertIn('StdChemistry.Hydrogen\nStdChemistry.Oxygen\n(2 rows)', out)

    def test_standalone_block(self):
        """Check a standalone chemistry block."""
        source = (
            'ontology: Batch\nversion: 1\nchemistry:\n  formulas:\n    Calcite: CaCO3\n'
        )
        self.assertIn('Ca=1, C=1, O=3', invoke('check', '-', source=source)[1])

    def test_rejected_edit(self):
        """Preserve the workspace after an invalid edit."""
        repl = Repl(EXAMPLE)
        with self.assertRaisesRegex(ValueError, 'unbalanced equation'):
            for line in [
                ':replace',
                *SOURCE.replace('4 Fe +', '2 Fe +').splitlines(),
                ':end',
            ]:
                repl.feed(line)
        self.assertEqual(repl.source, SOURCE)

    def test_formula_conflict(self):
        """Detect conflicting compound formulas."""
        with self.assertRaises(ValueError):
            checked(
                SOURCE.replace('facts:', 'facts:\n  - Water has_a chem.atomCount 4'),
                EXAMPLE,
            )

    def test_repl(self):
        """Exercise chemistry in the REPL."""
        code, out, err = invoke(
            source=(ROOT / 'examples/repl/chemistry.repl').read_text(encoding='utf8'),
        )
        self.assertEqual((code, err), (0, ''))
        for snippet in (
            'Ca=1, O=2, H=2',
            '18.015 g/mol',
            '≈ 2 mol',
            'BALANCED · Fe=4, O=6',
            '2 mol of Fe2O3',
        ):
            self.assertIn(snippet, out)

    def test_cli(self):
        """Run chemistry commands."""
        self.assertEqual(
            invoke('chemistry', 'balance', 'Fe + O2 -> Fe2O3'),
            (0, IRON + '\n', ''),
        )
        code, out, err = invoke('chemistry', 'check', 'Fe + O2 -> Fe2O3')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('O 2 → 3', err)
        self.assertIn(
            'VALUE UNIT of FORMULA to UNIT',
            invoke(
                'chemistry',
                'convert',
                '--help',
            )[1],
        )
        self.assertEqual(
            invoke('chemistry', 'convert', '36.03', 'g', 'of', 'H2O', 'to', 'mol'),
            (0, '≈ 2 mol\n', ''),
        )

    def test_single_valued_attributes(self):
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
        self.assertEqual((status, err), (1, ''))
        self.assertIn('DISPROVED goal Book.A', out)
        self.assertIn('UNKNOWN goal Book.B', out)


# !SECTION
