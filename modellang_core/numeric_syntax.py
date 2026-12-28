"""
:mod:`modellang_core.numeric_syntax` module.

Parse exact rational values and split arithmetic and comparison expressions.
"""

import re
from collections.abc import Sequence
from fractions import Fraction
from operator import ge, le, ne

from .kernel import require
from .parsing import COMPARISONS

# SECTION: CONSTANTS


NUMBER = r'-?(?:[0-9]+/[0-9]+|[0-9]+(?:\.[0-9]+)?)'
OPS = {**COMPARISONS, '!=': ne, '<=': le, '>=': ge}
# Match multi-character operators before their single-character prefixes.
COMPARISON_TOKENS = tuple(sorted(OPS, key=len, reverse=True))


# !SECTION


# SECTION: FUNCTIONS


def comparison(
    text: str,
    *,
    missing: str,
) -> tuple[str, str, str]:
    """
    Split a required comparison outside parenthesized expressions.

    Parameters
    ----------
    text : str
        Claim containing two numeric expressions.
    missing : str
        Diagnostic for a claim without a comparison operator.

    Returns
    -------
    tuple of str
        Left operand, comparison operator, and right operand.

    Raises
    ------
    ValueError
        If the operator is missing or parentheses are unbalanced.
    """
    parts = split(text, COMPARISON_TOKENS)
    if parts is None:
        raise ValueError(missing)
    return parts


def number(
    text: str,
    prob: bool = False,
) -> Fraction:
    """
    Parse an exact number and enforce probability bounds when required.

    Parameters
    ----------
    text : str
        Source text to interpret.
    prob : bool, optional
        Whether to enforce the closed unit interval.

    Returns
    -------
    Fraction
        Exact rational value.

    Raises
    ------
    ValueError
        If the denominator is zero or the probability is out of range.
    """
    require(re.fullmatch(NUMBER, text), 'expected an exact rational number: ' + text)
    try:
        value = Fraction(text)
    except ZeroDivisionError:
        raise ValueError('zero denominator') from None
    require(not prob or 0 <= value <= 1, 'probability outside [0,1]: ' + text)
    return value


def split(
    text: str,
    ops: Sequence[str],
    *,
    first: bool = False,
) -> tuple[str, str, str] | None:
    """
    Locate the operator that divides the current expression.

    Parameters
    ----------
    text : str
        Source text to interpret.
    ops : sequence
        Operators eligible for splitting the expression.
    first : bool, optional
        Choose the first top-level separator. Arithmetic uses the last
        operator by default to preserve left associativity.

    Returns
    -------
    tuple or None
        Left operand, operator, and right operand when a split exists.
    """
    depth = 0
    choice: tuple[int, str] | None = None
    i = 0
    while i < len(text):
        c = text[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        elif not depth and i:
            op = next((s for s in ops if text.startswith(s, i)), None)
            if op and not (op == '-' and text[:i].rstrip().endswith(('+', '-', '*'))):
                if not first or choice is None:
                    choice = i, op
                i += len(op)
                continue
        require(depth >= 0, 'unmatched parenthesis')
        i += 1
    require(depth == 0, 'unmatched parenthesis')
    if choice is None:
        return None
    index, op = choice
    return text[:index].strip(), op, text[index + len(op) :].strip()


# !SECTION
