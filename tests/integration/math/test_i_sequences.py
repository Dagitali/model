"""
:mod:`tests.integration.math.test_i_sequences` module.

Check pattern selection and prediction through discovery.
"""

from typing import Self

import pytest

from modellang_core import discover
from tests import EXAMPLES
from tests.support import checked_field

# SECTION: CONSTANTS


SEQUENCES = (EXAMPLES / 'discovery/sequences.model').read_text(encoding='utf-8')
TRIANGULAR_TERMS = '[1, 3, 6, 10, 15, 21, 28]'


# !SECTION

# SECTION: TESTS


class TestSequenceDiscovery:
    """Exercise discovery on observed terms with different growth rates."""

    def test_no_interpolation_from_single_difference(self: Self) -> None:
        """Require enough differences to justify interpolation."""
        assert discover(SEQUENCES.replace(TRIANGULAR_TERMS, '[1,3,8]')) == []

    def test_patterns(self: Self) -> None:
        """Compare candidate sequence patterns."""
        for terms, next_value in [
            ([0, 1, 1, 2, 3, 5], '8'),
            ([8, 4, 2, 1], '1/2'),
            ([-3, -1, 1, 3], '5'),
            ([2, 2, 2], '2'),
        ]:
            rows = discover(SEQUENCES.replace(TRIANGULAR_TERMS, str(terms)))
            assert {r['prediction'] for r in rows} == {next_value}

    def test_sequence_degree_limit(self: Self) -> None:
        """Extrapolate degree six and leave higher degrees undecided."""
        terms = [n**6 for n in range(1, 9)]
        rows = discover(SEQUENCES.replace(TRIANGULAR_TERMS, str(terms)))
        assert [row['prediction'] for row in rows] == [str(9**6)] * 3
        assert all(row['observations'] == terms for row in rows)
        higher = [n**7 for n in range(1, 10)]
        assert discover(SEQUENCES.replace(TRIANGULAR_TERMS, str(higher))) == []

    @pytest.mark.parametrize('method', ['differences', 'recurrence', 'polynomial'])
    def test_single_sequence_method(
        self: Self,
        method: str,
    ) -> None:
        """
        Emit only the requested method while preserving the prediction.

        Parameters
        ----------
        method : str
            Single method selected for triangular numbers.
        """
        source = SEQUENCES.partition('methods:')[0] + f'methods:\n        - {method}\n'
        (row,) = discover(source)
        assert (row['kind'], row['prediction']) == (method, '36')

    def test_triangular(self: Self) -> None:
        """Identify the triangular sequence."""
        rows = discover(SEQUENCES, prove=True)
        assert [r['kind'] for r in rows] == ['differences', 'recurrence', 'polynomial']
        assert all(r['prediction'] == '36' and r['status'] == 'SUPPORTED' for r in rows)
        assert 'n*(n + 1)/2' in checked_field(rows[-1], 'statement', str)


# !SECTION
