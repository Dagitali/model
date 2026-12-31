"""
:mod:`tests.unit.math.expressions.test_u_parser` module.

Check operator precedence, domain constraints, and invalid functions.
"""

from typing import Self

from modellang_core.language.resolution import Module
from modellang_core.math.expressions.parser import Expression
from tests.support import InvalidInputSuite

from . import BASE

# SECTION: TESTS


class TestParser:
    """Check tree structure independently of numerical results."""

    def test_precedence(self: Self) -> None:
        """Bind powers before negation and associate powers to the right."""
        scope = Module('T', ('T', {}, [], []), '')
        assert Expression('-2^3^2', scope).parse() == (
            'sign-',
            ('^', ('literal', '2'), ('^', ('literal', '3'), ('literal', '2'))),
        )


@InvalidInputSuite.cases(
    [
        ('()', 'empty parentheses'),
        ('*', 'unexpected token *'),
        ('mod(1,0)', 'positive integer constant'),
        ('mod(3,-2)', 'positive integer constant'),
        ('gcf(1/2,3)', 'gcf requires integers'),
        ('divides(2)', 'wrong argument count for divides'),
        ('congruent(2,3,0)', 'positive integer constant'),
        ('3/0', 'nonzero constant'),
        ('3^(-1)', 'integer exponent'),
        ('complement({2},{1})', 'outside complement universe'),
        ('3 ∪ 4', 'expected a finite set'),
        ('abs({1})', 'abs expects a constant'),
        ('2 + true', 'expected numbers'),
        ('3 + ?x', 'free variable ?x'),
        ('3 ^ 1001', 'integer exponent'),
        ('3 + (4', 'expected ), found end'),
        ('unknown(2)', 'undeclared name'),
        ('1 + 2 extra', 'unexpected token extra'),
    ],
)
class TestInvalidMathExpressions(InvalidInputSuite):
    """Reject invalid integer operands and malformed math expressions."""

    prefix = BASE + 'evaluate:\n  result: '


# !SECTION
