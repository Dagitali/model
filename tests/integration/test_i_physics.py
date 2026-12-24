"""
:mod:`tests.integration.test_i_physics` module.

Test mechanics expressions and measurement syntax.

Notes
-----
Check forces, unit products and the limits of dimensional analysis.
"""

from typing import Self

import pytest

from modellang_core import Repl
from modellang_core.certificates import checked
from modellang_core.physics import LAWS, SYMBOLS, check, evaluate
from modellang_core.si import parse_unit
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import cli_output, invoke
from tests.support.repl import ReplSuite, run_script

# SECTION: CONSTANTS


CART = EXAMPLES / 'sciences/physics.model'
EXAMPLE = CART.read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('F=m*v', 'incompatible dimensions'),
        ('v=v0+a', 'incompatible dimensions'),
        ('v=v0+speed', 'scalar/vector mismatch'),
        ('F=m*speed/t', 'scalar/vector mismatch'),
        ('F=m*a*t', 'incompatible dimensions'),
        ('K=m*v^2/2', 'powers require a scalar'),
        ('W=F*r', 'choose dot or cross'),
        ('P=dot(m,v)', 'require two vectors'),
        ('W=cross(F,r)', 'scalar/vector mismatch'),
        ('m=p/v', 'cannot divide by a vector'),
        ('F=a^13', 'integer exponent from -12 through 12'),
        ('F=q', 'unknown quantity q'),
        ('F =', 'invalid equation syntax'),
        ('F==m*a', 'expected one equation'),
        ('x.y=F', 'unsupported physics expression'),
        ('F=abs(a)', 'unsupported physics expression'),
        ('p=v/0', 'zero denominator'),
        ('F=[a]', 'expected one equation'),
        ('F=m*a; v=0', 'expected one equation'),
    ],
)
class TestInvalidQuantityExpressions(InvalidInputSuite):
    """Reject invalid quantity expressions."""

    parse_input = staticmethod(check)


class TestMechanics:
    """Check dimensional reasoning and equations of motion."""

    @pytest.mark.parametrize('law', sorted(LAWS))
    def test_laws(
        self: Self,
        law: str,
    ) -> None:
        """
        Check the bundled mechanics laws.

        Parameters
        ----------
        law : str
            Name of the bundled law to check.
        """
        formula, conditions = LAWS[law]
        assert conditions
        target = SYMBOLS[formula.split()[0]][1]
        assert check(formula).dims == parse_unit(target).dimensions

    def test_force(self: Self) -> None:
        """Validate force dimensions."""
        assert check('F=m*a').dims == parse_unit('kg*m/s^2').dimensions
        assert check('F=-m*a') == check('F=m*a')
        assert check('F=a*m').vector
        assert check('p=F*t').vector
        assert not check('K=m*speed^2/2').vector

    def test_products(self: Self) -> None:
        """Combine quantities in products."""
        assert check('tau=cross(r,F)').vector
        assert not check('W=dot(F,r)').vector
        assert not check('P=W*t^-1').vector

    def test_limit_of_check(self: Self) -> None:
        """Check the scope of dimensional validation."""
        assert check('F=2*m*a') == check('F=m*a')

    def test_standard_quantities(self: Self) -> None:
        """Verify the standard physical quantities."""
        facts = checked(EXAMPLE, CART)[1]
        for name, _, _ in SYMBOLS.values():
            assert 'StdPhysics.' + name in facts.declared
        assert len(facts.physics_results) == 3

    def test_example(self: Self) -> None:
        """Run the mechanics example."""
        out = cli_output('run', CART)
        assert out.count('MATCH ') == 3
        assert (
            'PROVED goal Cart.CartOne has StdPhysics.secondLawAppliesIn Cart.Lab' in out
        )

    def test_bad_equation(self: Self) -> None:
        """Reject an invalid mechanics equation."""
        with pytest.raises(ValueError, match='second_law.*incompatible dimensions'):
            checked(EXAMPLE.replace('F = m*a', 'F = m*v'), CART)

    def test_no_assumed_shape(self: Self) -> None:
        """Require explicit scalar or vector information."""
        with pytest.raises(ValueError, match='scalar/vector'):
            checked(EXAMPLE.replace('vector N', 'scalar N'), CART)

    def test_diagnostic(self: Self) -> None:
        """Locate a dimensional diagnostic."""
        src = 'ontology: Test\nversion: 1\nphysics:\n  equations:\n    bad: F = m*v\n'
        code, out, err = invoke('check', '-', source=src)
        assert code == 2
        assert 'bad' in err
        assert 'VALID' not in out
        with pytest.raises(ValueError, match='use check EQUATION'):
            evaluate('unsupported')

    def test_cli(self: Self) -> None:
        """Run mechanics commands."""
        cli_output('physics', 'check', 'F = m*a')
        code, out, err = invoke('physics', 'check', 'F = m*v')
        assert (code, out) == (1, '')
        assert 'incompatible dimensions' in err
        assert 'constant mass' in cli_output('physics', 'laws')
        assert 'NetForce' in cli_output('physics', 'symbols')


class TestMechanicsSession(ReplSuite):
    """Check interactive mechanics commands and transactional edits."""

    def test_missing_condition(self: Self) -> None:
        """Handle a missing condition."""
        source = EXAMPLE.replace('  - CartOne is_a ph.ConstantMassSystem\n', '')
        self.shell.commit(source, CART)
        assert 'UNKNOWN' in self.send(':ask CartOne ph.secondLawAppliesIn Lab')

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
        with pytest.raises(ValueError, match='unknown quantity'):
            self.send(':physics check F=m*a')

    def test_repl(self: Self) -> None:
        """Inspect quantities interactively."""
        out = run_script('physics')
        assert 'MATCH scalar' in out
        assert 'MATCH vector' in out

    def test_rejected_update(self: Self) -> None:
        """Preserve valid state after a rejected update."""
        self.shell = Repl(CART)
        invalid = EXAMPLE.replace('F = m*a', 'F = m*v')
        self.send(':replace', *invalid.splitlines())
        with pytest.raises(ValueError, match='incompatible dimensions'):
            self.send(':end')
        assert self.shell.source == EXAMPLE


# !SECTION
