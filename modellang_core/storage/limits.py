"""
:mod:`modellang_core.storage.limits` module.

Validate row limits for stored queries and discovery results.
"""

from ..kernel import require

# SECTION: FUNCTIONS


def row_limit(
    value: str | None,
) -> int | None:
    """
    Validate the optional row cap for both planning and execution.

    Parameters
    ----------
    value : str, optional
        Decimal digits from the query.

    Returns
    -------
    int or None
        Validated cap, or no limit when the clause is absent.
    """
    if value is None:
        return None
    digits = value.lstrip('0')
    message = 'LIMIT must be 1..1000000'
    require(1 <= len(digits) <= 7 and digits.isdecimal(), message)
    limit = int(digits)
    require(1 <= limit <= 1_000_000, message)
    return limit


# !SECTION
