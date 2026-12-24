"""
:mod:`tests.support` package.

Shared helpers for MODEL tests.
"""

from collections.abc import Mapping

# SECTION: FUNCTIONS


def checked_field[T](
    record: Mapping[str, object],
    key: str,
    expected: type[T],
) -> T:
    """
    Validate a result field before using it in a more specific assertion.

    Parameters
    ----------
    record : Mapping
        Result returned by MODEL.
    key : str
        Required field name.
    expected : type
        Runtime type required by the test.

    Returns
    -------
    T
        Original value with its type checked.
    """
    value = record[key]
    assert isinstance(value, expected), (key, expected, value)
    return value


# !SECTION
