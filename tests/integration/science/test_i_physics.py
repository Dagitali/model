"""
:mod:`tests.integration.science.test_i_physics` module.

Test mechanics expressions and measurement syntax.

Notes
-----
Check forces, unit products, and the limits of dimensional analysis.
"""

from typing import Self

from modellang_core import Repl
from modellang_core.language.validation import checked
from modellang_core.science.physics import SYMBOLS
from tests import EXAMPLES
from tests.support.cli import cli_output, invoke
from tests.support.examples import InvalidDeclarationSuite
from tests.support.repl import ReplSuite, run_script

# SECTION: CONSTANTS


CART = EXAMPLES / 'sciences/physics.model'
EXAMPLE = CART.read_text(encoding='utf-8')


# !SECTION


# SECTION: TESTS


class TestMechanics:
    """Check mechanics declarations and command diagnostics."""

    def test_cli(self: Self) -> None:
        """Run mechanics commands."""
        cli_output('physics', 'check', 'F = m*a')
        code, out, err = invoke('physics', 'check', 'F = m*v')
        assert (code, out) == (1, '')
        assert 'incompatible dimensions' in err
        assert 'constant mass' in cli_output('physics', 'laws')
        assert 'NetForce' in cli_output('physics', 'symbols')

    def test_diagnostic(self: Self) -> None:
        """Locate a dimensional diagnostic."""
        src = 'ontology: Test\nversion: 1\nphysics:\n  equations:\n    bad: F = m*v\n'
        code, out, err = invoke('check', '-', source=src)
        assert code == 2
        assert 'bad' in err
        assert 'VALID' not in out

    def test_example(self: Self) -> None:
        """Run the mechanics example."""
        out = cli_output('run', CART)
        assert out.count('MATCH ') == 3
        assert (
            'PROVED goal Cart.CartOne has StdPhysics.secondLawAppliesIn Cart.Lab' in out
        )

    def test_standard_quantities(self: Self) -> None:
        """Verify the standard physical quantities."""
        facts = checked(EXAMPLE, CART)[1]
        assert hasattr(facts, 'declared') and hasattr(facts, 'physics_results')
        expected = {f'StdPhysics.{name}' for name, *_ in SYMBOLS.values()}
        assert expected.issubset(facts.declared)
        assert len(facts.physics_results) == 3


@InvalidDeclarationSuite.cases(
    [
        ('F = m*a', 'F = m*v', 'second_law: incompatible dimensions'),
        ('vector N', 'scalar N', 'second_law: scalar/vector mismatch'),
    ],
)
class TestInvalidMechanics(InvalidDeclarationSuite):
    """Require consistent dimensions and explicit scalar or vector shape."""

    example = EXAMPLE, CART


class TestMechanicsSession(ReplSuite):
    """Check interactive mechanics commands and transactional edits."""

    def test_custom_variables(self: Self) -> None:
        """Resolve user-defined quantities."""
        source = """ontology: Custom
version: 1
physics:
  quantities:
    length: scalar km
    duration: scalar s
    rate: scalar m/s
  equations:
    rate_check: rate = length/duration
"""
        self.shell.commit(source, None)
        out = self.send(':physics symbols', ':physics check length = rate*duration')
        assert 'length  scalar m' in out
        assert 'MATCH scalar m' in out
        self.assert_rejected(':physics check F=m*a', 'unknown quantity')

    def test_missing_condition(self: Self) -> None:
        """Handle a missing condition."""
        source = EXAMPLE.replace('  - CartOne is_a ph.ConstantMassSystem\n', '')
        self.shell.commit(source, CART)
        assert 'UNKNOWN' in self.send(':ask CartOne ph.secondLawAppliesIn Lab')

    def test_rejected_update(self: Self) -> None:
        """Preserve valid state after a rejected update."""
        self.shell = Repl(CART)
        invalid = EXAMPLE.replace('F = m*a', 'F = m*v')
        self.send(':replace', *invalid.splitlines())
        self.assert_rejected(':end', 'incompatible dimensions')
        assert self.shell.source == EXAMPLE

    def test_repl(self: Self) -> None:
        """Inspect quantities interactively."""
        out = run_script('physics')
        assert 'MATCH scalar' in out
        assert 'MATCH vector' in out


# !SECTION
