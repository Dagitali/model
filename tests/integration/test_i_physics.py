"""
:mod:`tests.integration.test_i_physics` module.

Test mechanics expressions and measurement syntax.

Notes
-----
Check forces, unit products and the limits of dimensional analysis.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Repl
from modellang_core.certificates import checked
from modellang_core.physics import LAWS, SYMBOLS, check, evaluate
from modellang_core.si import parse_unit
from tests.support.cli import invoke
from tests.support.repl import run_script

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
CART = ROOT / 'examples/sciences/physics.model'
EXAMPLE = CART.read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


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

    @pytest.mark.parametrize(
        'eq',
        [
            'F=m*v',
            'v=v0+a',
            'v=v0+speed',
            'F=m*speed/t',
            'F=m*a*t',
            'K=m*v^2/2',
            'W=F*r',
            'P=dot(m,v)',
            'W=cross(F,r)',
            'm=p/v',
            'F=a^13',
            'F=q',
            'F =',
            'F==m*a',
            'x.y=F',
            'F=abs(a)',
            'p=v/0',
            'F=[a]',
            'F=m*a; v=0',
        ],
    )
    def test_invalid(
        self: Self,
        eq: str,
    ) -> None:
        """
        Reject invalid quantity expressions.

        Parameters
        ----------
        eq : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            check(eq)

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
        status, out, err = invoke('run', str(CART))
        assert (status, err) == (0, '')
        assert out.count('MATCH ') == 3
        assert (
            'PROVED goal Cart.CartOne has StdPhysics.secondLawAppliesIn Cart.Lab' in out
        )

    def test_missing_condition(self: Self) -> None:
        """Handle a missing condition."""
        source = EXAMPLE.replace('  - CartOne is_a ph.ConstantMassSystem\n', '')
        shell = Repl()
        with redirect_stdout(StringIO()) as out:
            shell.commit(source, CART)
            shell.feed(':ask CartOne ph.secondLawAppliesIn Lab')
        assert 'UNKNOWN' in out.getvalue()

    def test_bad_equation(self: Self) -> None:
        """Reject an invalid mechanics equation."""
        with pytest.raises(ValueError, match='second_law.*incompatible dimensions'):
            checked(EXAMPLE.replace('F = m*a', 'F = m*v'), CART)

    def test_no_assumed_shape(self: Self) -> None:
        """Require explicit scalar or vector information."""
        with pytest.raises(ValueError, match='scalar/vector'):
            checked(EXAMPLE.replace('vector N', 'scalar N'), CART)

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
        session = Repl()
        with redirect_stdout(StringIO()) as out:
            session.commit(source, None)
            session.feed(':physics symbols')
            session.feed(':physics check length = rate*duration')
            with pytest.raises(ValueError, match='unknown quantity'):
                session.feed(':physics check F=m*a')
        assert 'length  scalar m' in out.getvalue()
        assert 'MATCH scalar m' in out.getvalue()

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
        assert invoke('physics', 'check', 'F = m*a')[0] == 0
        code, out, err = invoke('physics', 'check', 'F = m*v')
        assert (code, out) == (1, '')
        assert 'incompatible dimensions' in err
        assert 'constant mass' in invoke('physics', 'laws')[1]
        assert 'NetForce' in invoke('physics', 'symbols')[1]

    def test_repl(self: Self) -> None:
        """Inspect quantities interactively."""
        out = run_script('physics')
        assert 'MATCH scalar' in out
        assert 'MATCH vector' in out

    def test_rejected_update(self: Self) -> None:
        """Preserve valid state after a rejected update."""
        session = Repl(CART)
        with pytest.raises(ValueError):
            for line in [
                ':replace',
                *EXAMPLE.replace('F = m*a', 'F = m*v').splitlines(),
                ':end',
            ]:
                session.feed(line)
        assert session.source == EXAMPLE


# !SECTION
