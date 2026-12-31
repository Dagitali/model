"""
:mod:`tools.prototype_defeasible` module.

Resolve explicitly ranked defaults about one ground claim.
"""

from collections.abc import Sequence
from typing import Literal

# SECTION: FUNCTIONS


def conclude(
    facts: set[str],
    defaults: Sequence[tuple[str, int, bool]],
    *,
    strict: bool | None = None,
) -> Literal['supported', 'opposed', 'conflict', 'unknown']:
    """
    Resolve applicable defaults without chaining tentative conclusions.

    Parameters
    ----------
    facts : set of str
        Established trigger names for one individual.
    defaults : sequence of triples
        Trigger, integer priority, and polarity of the conclusion.
    strict : bool or None, optional
        Established truth value of the target if known.

    Returns
    -------
    str
        Direction of support, conflict at top priority, or no support.

    Raises
    ------
    ValueError
        If a priority or truth value is malformed.
    """
    if strict is not None and not isinstance(strict, bool):
        raise ValueError('expected a Boolean strict fact')
    best = None
    votes: set[bool] = set()
    for trigger, rank, polarity in defaults:
        if type(rank) is not int or not isinstance(polarity, bool):
            raise ValueError('expected an integer priority and Boolean conclusion')
        if trigger not in facts:
            continue
        if best is None or rank > best:
            best = rank
            votes.clear()
        if rank == best:
            votes.add(polarity)
    if strict is not None:
        return 'supported' if strict else 'opposed'
    if not votes:
        return 'unknown'
    if len(votes) > 1:
        return 'conflict'
    return 'supported' if True in votes else 'opposed'


# !SECTION
