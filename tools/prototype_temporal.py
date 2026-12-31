"""
:mod:`tools.prototype_temporal` module.

Monitor a response property on a finite trace or an unfinished prefix.
"""

from collections.abc import Sequence
from typing import Literal

# SECTION: FUNCTIONS


def response(
    trace: Sequence[tuple[bool, bool]],
    *,
    complete: bool,
) -> tuple[Literal['satisfied', 'violated', 'pending'], int | None]:
    """
    Check whether every trigger has a simultaneous or later response.

    Parameters
    ----------
    trace : sequence of pairs
        Trigger and response truth values in chronological order.
    complete : bool
        Whether the trace has ended.

    Returns
    -------
    tuple
        Verdict and zero-based index of the earliest unanswered trigger.

    Raises
    ------
    ValueError
        If the trace is empty or observations are not Boolean.
    """
    if not trace or not isinstance(complete, bool):
        raise ValueError('expected a nonempty trace and a Boolean completion flag')
    unanswered = None
    for index, (trigger, reply) in enumerate(trace):
        if not isinstance(trigger, bool) or not isinstance(reply, bool):
            raise ValueError('expected Boolean observations')
        if reply:
            unanswered = None
        elif trigger and unanswered is None:
            unanswered = index
    if not complete:
        return 'pending', unanswered
    if unanswered is not None:
        return 'violated', unanswered
    return 'satisfied', None


# !SECTION
