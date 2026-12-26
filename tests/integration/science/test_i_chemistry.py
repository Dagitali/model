"""
:mod:`tests.integration.science.test_i_chemistry` module.

Test molecular formulas and stoichiometry.

Notes
-----
Check the generated element table, declarations, and interactive edits.
"""

from collections.abc import Callable
from typing import Self

from modellang_core import Repl
from modellang_core.science.chemistry import ELEMENTS
from tests import EXAMPLES, ROOT
from tests.support.cli import cli_output, invoke
from tests.support.examples import InvalidDeclarationSuite
from tests.support.repl import ReplSuite, run_script
from tools import build_chemistry

# SECTION: CONSTANTS


ontology: Callable[[], str] = build_chemistry.ontology
EXAMPLE = EXAMPLES / 'sciences/chemistry.model'
SOURCE = EXAMPLE.read_text(encoding='utf-8')
IRON = '4 Fe + 3 O2 -> 2 Fe2O3'


# !SECTION


# SECTION: TESTS


class TestChemistryIntegration(ReplSuite):
    """Check chemistry declarations across the parser and user interfaces."""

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

    def test_example(self: Self) -> None:
        """Run the chemistry example."""
        out = cli_output('run', EXAMPLE)
        assert out.count('PROVED goal') == 7
        assert 'oxide_amount · 2 mol of Fe2O3' in out
        assert 'StdChemistry.Hydrogen\nStdChemistry.Oxygen\n(2 rows)' in out

    def test_rejected_edit(self: Self) -> None:
        """Preserve the workspace after an invalid edit."""
        self.shell = Repl(EXAMPLE)
        self.send(':replace', *SOURCE.replace('4 Fe +', '2 Fe +').splitlines())
        self.assert_rejected(':end', 'unbalanced equation')
        assert self.shell.source == SOURCE

    def test_repl(self: Self) -> None:
        """Exercise chemistry in the REPL."""
        out = run_script('chemistry')
        assert 'Ca=1, O=2, H=2' in out
        assert '18.015 g/mol' in out
        assert '≈ 2 mol' in out
        assert 'BALANCED · Fe=4, O=6' in out
        assert '2 mol of Fe2O3' in out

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
        out = cli_output('prove', '-', source=source, expected=1)
        assert 'DISPROVED goal Book.A' in out
        assert 'UNKNOWN goal Book.B' in out

    def test_standalone_block(self: Self) -> None:
        """Check a standalone chemistry block."""
        source = f"""ontology: Batch
version: 1
chemistry:
  formulas:
    Calcite: CaCO3
  calculations:
    oxide_amount: stoich 4 mol of Fe to mol of Fe2O3 in {IRON}"""
        out = cli_output('check', '-', source=source)
        assert 'Ca=1, C=1, O=3' in out
        assert 'oxide_amount · 2 mol of Fe2O3' in out

    def test_table(self: Self) -> None:
        """Compare the generated element table with the bundled ontology."""
        assert [item[0] for item in ELEMENTS.values()] == list(range(1, 119))
        assert len({item[1] for item in ELEMENTS.values()}) == 118
        assert sum(data[2] is not None for data in ELEMENTS.values()) == 84
        source = ROOT / 'modellang_core/stdlib/chemistry.model'
        assert source.read_text(encoding='utf-8') == ontology()


@InvalidDeclarationSuite.cases(
    [
        ('molar-mass H2O', 'convert', 'water_mass: expected convert VALUE'),
        ('molar-mass H2O', 'other', 'water_mass: use count'),
        (
            'facts:',
            'facts:\n  - Water has_a chem.atomCount 4',
            'incompatible values of StdChemistry.atomCount',
        ),
    ],
)
class TestInvalidChemistry(InvalidDeclarationSuite):
    """Reject malformed calculations and conflicting compound formulas."""

    example = SOURCE, EXAMPLE


# !SECTION
