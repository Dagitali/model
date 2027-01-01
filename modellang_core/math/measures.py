"""
:mod:`modellang_core.math.measures` module.

Compute and compare exact Shannon measures for finite distributions.
"""

from __future__ import annotations

from collections.abc import Iterable
from fractions import Fraction
from typing import TYPE_CHECKING

from ..kernel import require
from .distributions import Distribution, event

if TYPE_CHECKING:
    import sympy as sp  # type: ignore[import-untyped]

# SECTION: FUNCTIONS


def compare(
    x: Fraction | sp.Expr,
    op: str,
    y: Fraction | sp.Expr,
) -> bool | None:
    """
    Compare two symbolic quantities when their order is known.

    Parameters
    ----------
    x : object
        Left operand or item under consideration.
    op : str
        Operation or operator to apply.
    y : object
        Right operand in the operation.

    Returns
    -------
    bool or None
        Comparison outcome when decidable.
    """
    from sympy import sympify

    delta = (sympify(x) - y).expand()
    result: bool | None = {
        '=': delta.is_zero,
        '!=': delta.is_nonzero,
        '≠': delta.is_nonzero,
        '<': delta.is_negative,
        '>': delta.is_positive,
        '<=': delta.is_nonpositive,
        '≤': delta.is_nonpositive,
        '>=': delta.is_nonnegative,
        '≥': delta.is_nonnegative,
    }[op]
    return result


def entropy(
    masses: Iterable[Fraction],
) -> sp.Expr:
    """
    Compute entropy in bits from exact probability masses.

    Parameters
    ----------
    masses : sequence
        Probabilities of the possible outcomes.

    Returns
    -------
    sympy.Expr
        Entropy expressed in bits.
    """
    from sympy import S, log

    def bits(
        n: int,
    ) -> sp.Expr:
        """
        Express a base-two logarithm using its power-of-two factor.

        Parameters
        ----------
        n : int
            Positive integer whose logarithm is needed.

        Returns
        -------
        sympy.Expr
            Exact base-two logarithm.
        """
        power = (n & -n).bit_length() - 1
        return power + log(n >> power) / log(2)

    return sum(
        (p * (bits(p.denominator) - bits(p.numerator)) for p in masses if p),
        S.Zero,
    ).expand()


def evaluate(
    engine: Distribution,
    fn: str,
    arg: str,
) -> sp.Expr:
    """
    Evaluate an information measure against the probability model.

    Parameters
    ----------
    engine : Engine
        Probability model for the requested measure.
    fn : str
        Name of the requested calculation.
    arg : str
        Argument following the operation name.

    Returns
    -------
    sympy.Expr
        Requested information quantity.

    Raises
    ------
    ValueError
        If the arguments lack a shared distribution or weighted events.
    """
    sep = ' given ' if fn in ('conditional_entropy', 'information_gain') else ','
    args = [s.strip() for s in arg.split(sep)]
    require(
        len(args) == (1 if fn == 'entropy' else 2) and all(args),
        f'expected {fn}(' + ('X' if fn == 'entropy' else 'X' + sep + 'Y') + ')',
    )
    a, b = args[0], args[-1]
    variables = engine.data['variables']
    if a == b and a in variables:
        masses = [Fraction(v) for v in variables[a].values()]
        x = y = joint = entropy(masses)
    elif a in variables or b in variables:
        pair = next(
            (
                t
                for t in engine.data.get('pairs', {}).values()
                if set(t['names']) == {a, b}
            ),
            None,
        )
        if pair is None:
            raise ValueError('a shared joint distribution is required')
        masses = [Fraction(row[2]) for row in pair['rows']]
        x, y = (entropy(map(Fraction, variables[k].values())) for k in (a, b))
        # Exact independence avoids uncancelled logarithms for non-dyadic tables.
        left, right = (variables[key] for key in pair['names'])
        independent = all(
            Fraction(p) == Fraction(left[i]) * Fraction(right[j])
            for i, j, p in pair['rows']
        )
        joint = x + y if independent else entropy(masses)
    else:
        require(engine.weights, 'expected a declared variable or weighted event')
        u, v = event(a), event(b)
        p, q = engine.weighted_mass(u), engine.weighted_mass(v)
        both = engine.weighted_mass(('∧', u, v))
        masses = [both, p - both, q - both, 1 - p - q + both]
        x, y = entropy([p, 1 - p]), entropy([q, 1 - q])
        joint = x + y if both == p * q else entropy(masses)
    engine.trace.append(
        dict(
            measure=fn,
            arguments=args,
            unit='bits',
            masses=list(map(str, masses)),
            hx=str(x),
            hy=str(y),
            hxy=str(joint),
        ),
    )
    return {
        'entropy': x,
        'joint_entropy': joint,
        'conditional_entropy': joint - y,
        'mutual_information': x + y - joint,
        'information_gain': x - (joint - y),
    }[fn].expand()


# !SECTION
