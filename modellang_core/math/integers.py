"""
:mod:`modellang_core.math.integers` module.

Integer operations shared by exact calculations and quantified statements.
"""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from math import gcd, lcm
from types import ModuleType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import z3

# SECTION: CONSTANTS


NAMES = {'gcf', 'gcd', 'lcm', 'divides', 'mod', 'congruent'}


# !SECTION


# SECTION: FUNCTIONS


def compute(
    name: str,
    args: Sequence[Fraction | z3.ArithRef],
    z: ModuleType | None = None,
) -> Fraction | bool | z3.ExprRef:
    """
    Apply an integer operation to concrete or symbolic operands.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    args : sequence
        Operands in the order supplied by the caller.
    z : module, optional
        Solver bindings for symbolic operations.

    Returns
    -------
    object
        Exact or symbolic result of the requested operation.

    Raises
    ------
    ValueError
        If the operand count or integer domain is invalid.
    """
    if name in ('gcf', 'gcd', 'lcm'):
        if len(args) < 2:
            raise ValueError(f'{name} expects at least two integers')
    elif len(args) != (3 if name == 'congruent' else 2):
        raise ValueError(f'wrong argument count for {name}')
    values: list[int | z3.ArithRef] = []
    for x in args:
        if isinstance(x, Fraction) and x.denominator == 1:
            values.append(int(x))
        elif (
            not isinstance(x, Fraction)
            and z is not None
            and z.is_arith(x)
            and x.is_int()
            and name in ('divides', 'mod', 'congruent')
        ):
            values.append(x)
        else:
            raise ValueError(
                f'{name} requires integers (GCF and LCM require concrete arguments)',
            )
    if name in ('gcf', 'gcd', 'lcm'):
        return Fraction((lcm if name == 'lcm' else gcd)(*values))
    if name == 'divides':
        a, b = values
        if isinstance(a, int):
            return b == 0 if a == 0 else b % abs(a) == 0
        if z is None:
            raise ValueError('symbolic division requires a solver')
        return z.If(a == 0, b == 0, b % a == 0)
    modulus = values[-1]
    if not isinstance(modulus, int) or modulus <= 0:
        raise ValueError('modulus must be a positive integer constant')
    if name == 'congruent':
        return (values[0] - values[1]) % modulus == 0
    answer = values[0] % modulus
    return Fraction(answer) if isinstance(answer, int) else answer


# !SECTION
