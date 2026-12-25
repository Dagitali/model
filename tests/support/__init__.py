"""
:mod:`tests.support` package.

Shared helpers for MODEL tests.
"""

from collections.abc import Callable, Mapping
from functools import partial
from typing import Self

import pytest

from modellang_core import parse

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


# SECTION: CLASSES


class InvalidInputSuite:
    """Check parser diagnostics against a suite's invalid source examples."""

    cases = partial(pytest.mark.parametrize, ('text', 'diagnostic'))
    prefix = ''
    parse_input: Callable[[str], object] = staticmethod(parse)

    def test_invalid_input(
        self: Self,
        text: str,
        diagnostic: str,
    ) -> None:
        """
        Reject the input for the expected reason.

        Parameters
        ----------
        text : str
            Invalid source for this parser.
        diagnostic : str
            Literal error fragment, including the line number when relevant.
        """
        with pytest.raises(ValueError) as error:
            self.parse_input(self.prefix + text)
        assert diagnostic in str(error.value)


# !SECTION
