"""
:mod:`tools.prototype_deontic` module.

Evaluate a single action across ideal alternatives.
"""

from collections.abc import Mapping
from typing import Literal

# SECTION: FUNCTIONS


def duty(
    alternatives: Mapping[str, bool],
) -> Literal['required', 'forbidden', 'optional']:
    """
    Classify an action from explicit valuations in ideal worlds.

    Parameters
    ----------
    alternatives : mapping
        Ideal world names and whether the action occurs in each.

    Returns
    -------
    str
        Required in all, forbidden in all, or optional across worlds.

    Raises
    ------
    ValueError
        If no ideal world exists or a valuation is incomplete.
    """
    if not alternatives or not all(isinstance(v, bool) for v in alternatives.values()):
        raise ValueError('expected at least one ideal world and a Boolean per world')
    if all(alternatives.values()):
        return 'required'
    if any(alternatives.values()):
        return 'optional'
    return 'forbidden'


# !SECTION
