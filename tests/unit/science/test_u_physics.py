"""
:mod:`tests.unit.science.test_u_physics` module.

Test dimensional analysis of scalar and vector expressions.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import si
from modellang_core.science import physics
from tests.support import InvalidInputSuite

# SECTION: CONSTANTS


check: Callable[[str], physics.Quantity] = physics.check
parse_unit: Callable[[str], si.Unit] = si.parse_unit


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
        ('F=m//a', 'unsupported physics expression'),
        ('F=abs(a)', 'unsupported physics expression'),
        ('p=v/0', 'zero denominator'),
        ('F=[a]', 'expected one equation'),
        ('F=m*a; v=0', 'expected one equation'),
    ],
)
class TestInvalidQuantityExpressions(InvalidInputSuite):
    """Reject invalid quantity expressions."""

    parse_input = staticmethod(check)


class TestDimensionalAnalysis:
    """Check dimensional reasoning and equations of motion."""

    @pytest.mark.parametrize('law', sorted(physics.LAWS))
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
        formula, conditions = physics.LAWS[law]
        assert conditions
        target = physics.SYMBOLS[formula.split()[0]][1]
        assert check(formula).dims == parse_unit(target).dimensions

    def test_force(self: Self) -> None:
        """Preserve force dimensions through unary negation and scaling."""
        force = check('F=m*a')
        assert force.dims == parse_unit('kg*m/s^2').dimensions
        assert check('F=-m*a') == force
        assert check('F=2*m*a') == force
        assert check('F=a*m').vector
        assert check('p=F*t').vector
        assert not check('K=m*speed^2/2').vector

    def test_products(self: Self) -> None:
        """Combine quantities in products."""
        assert check('tau=cross(r,F)').vector
        assert not check('W=dot(F,r)').vector
        assert not check('P=W*t^-1').vector

    def test_unknown_operation(self: Self) -> None:
        """Report supported mechanics commands for an unknown operation."""
        evaluate: Callable[[str], str] = physics.evaluate
        with pytest.raises(ValueError, match='use check EQUATION'):
            evaluate('unsupported')


# !SECTION
