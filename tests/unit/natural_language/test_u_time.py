"""
:mod:`tests.unit.natural_language.test_u_time` module.

Test temporal sentence validation and interval normalization.
"""

from collections.abc import Callable
from datetime import date
from itertools import permutations
from typing import Self

import pytest

from modellang_core.natural_language import time
from modellang_core.natural_language.time import compile_time
from tests.support import InvalidInputSuite, checked_field

# SECTION: TESTS


class TestTimeBoundaries:
    """Exercise time boundaries."""

    def test_adjacent_periods(self: Self) -> None:
        """Merge consecutive years and retain the pronoun's referent."""
        result = compile_time('Alice was a student in 2020. She was a student in 2021.')
        first, last = checked_field(result, 'records', list)
        assert first['bounds'] == ['2020-01-01', '2021-01-01']
        assert last['bounds'] == ['2020-01-01', '2022-01-01']
        assert last['referent'] == 'Alice'

    def test_bare_year(self: Self) -> None:
        """Interpret a bare year as the first day of January."""
        boundary: Callable[[str], int] = time.boundary
        assert (
            boundary('2026') == boundary('2026-01-01') == date(2026, 1, 1).toordinal()
        )
        assert boundary('2026') < boundary('2026-01-02')

    @pytest.mark.parametrize('years', tuple(permutations((2020, 2021, 2022))))
    def test_contiguous_years(
        self: Self,
        years: tuple[int, int, int],
    ) -> None:
        """
        Merge consecutive years regardless of sentence order.

        Parameters
        ----------
        years : tuple of int
            Order in which the speaker reports the three years.
        """
        text = ' '.join(f'Alice was a student in {year}.' for year in years)
        result = compile_time(text)
        assert (
            result['model']
            == compile_time(
                'Alice was a student from 2020 until 2023.',
            )['model']
        )
        records = checked_field(result, 'records', list)
        assert records[-1]['bounds'] == ['2020-01-01', '2023-01-01']

    def test_invalid_name(self: Self) -> None:
        """Validate the ontology name independently of the timeline."""
        with pytest.raises(ValueError, match='invalid ontology name'):
            compile_time('Alice was a teacher in 2020.', name='two words')

    def test_leap_day_bridge(self: Self) -> None:
        """Keep a real gap until the speaker supplies the missing leap day."""
        text = 'Alice was a student on 2024-02-28. She was a student on 2024-03-01.'
        with pytest.raises(ValueError, match='contiguous'):
            compile_time(text)
        result = compile_time(text + ' She was a student on 2024-02-29.')
        records = checked_field(result, 'records', list)
        assert records[1]['bounds'] == ['2024-03-01', '2024-03-02']
        assert records[2]['bounds'] == ['2024-02-28', '2024-03-02']
        assert records[2]['referent'] == 'Alice'


@InvalidInputSuite.cases(
    [
        ('Alice was a teacher in 2020', 'expected a period'),
        ('Alice.', 'sentence 1: expected a named individual'),
        ('Someone was a student in 2020.', 'expected a named individual'),
        ('Alice sleeps.', 'unsupported temporal statement'),
        ('Alice was a teacher from 2021 until 2020.', 'empty or reversed'),
        ('Alice was a student in 2020. She was a student in 2022.', 'contiguous'),
        ('Alice was a student in 2020. She was a student in 2018.', 'contiguous'),
        (
            'Alice was a teacher in 2020. Bob was a teacher in 2020. He was a teacher in 2021.',
            'sentence 3: clarification required for He',
        ),
    ],
)
class TestInvalidTimelines(InvalidInputSuite):
    """Reject ambiguous subjects, malformed sentences, and invalid periods."""

    parse_input = staticmethod(compile_time)


# !SECTION
