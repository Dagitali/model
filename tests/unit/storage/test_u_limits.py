"""
:mod:`tests.unit.storage.test_u_limits` module.

Exercise shared row-limit validation.
"""

from typing import Self

import pytest

from modellang_core.storage.limits import row_limit

# SECTION: TESTS


class TestRowLimit:
    """Validate caps before converting unbounded decimal strings."""

    @pytest.mark.parametrize(
        ('value', 'expected'),
        [
            (None, None),
            ('0' * 5000 + '1', 1),
            ('1000000', 1_000_000),
        ],
        ids=['absent', 'padded', 'maximum'],
    )
    def test_bounds(
        self: Self,
        value: str | None,
        expected: int | None,
    ) -> None:
        """
        Preserve omitted and inclusive limits.

        Parameters
        ----------
        value : str or None
            Parsed clause.
        expected : int or None
            Normalized cap.
        """
        assert row_limit(value) == expected

    @pytest.mark.parametrize(
        'value',
        ['', '000', '-1', '1.2', '1000001', pytest.param('9' * 5000, id='long')],
    )
    def test_invalid(
        self: Self,
        value: str,
    ) -> None:
        """
        Report the same range diagnostic for invalid limits.

        Parameters
        ----------
        value : str
            Invalid decimal input.
        """
        with pytest.raises(ValueError, match=r'^LIMIT must be 1\.\.1000000$'):
            row_limit(value)


# !SECTION
