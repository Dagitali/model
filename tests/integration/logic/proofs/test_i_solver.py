"""
:mod:`tests.integration.logic.proofs.test_i_solver` module.

Check source labels in proofs from independent solver clients.
"""

from typing import Self

import pytest

from tests import EXAMPLES
from tests.support.cli import cli_output

# SECTION: TESTS


class TestSolverSupport:
    """Keep support attached to the correct goal in CLI reports."""

    @pytest.mark.parametrize(
        ('example', 'goal', 'support'),
        [
            (
                'geometry',
                'Euclidean / TriangleAngleSum = 180',
                'Euclidean [ParallelPostulate], '
                'Geometry [MetricSpace ∧ ParallelPostulate ⇒ TriangleAngleSum = 180], '
                'Geometry [MetricSpace]',
            ),
            (
                'intervals',
                'LeapDay after Opening',
                'LeapDay [2024-02-29, 2024-03-01), Opening [2024-01-01, 2024-01-02)',
            ),
        ],
    )
    def test_support(
        self: Self,
        example: str,
        goal: str,
        support: str,
    ) -> None:
        """
        Verify stable ordering of context and interval labels.

        Parameters
        ----------
        example : str
            Stem of the example file.
        goal : str
            Proved statement in the report.
        support : str
            Expected labels in display order.
        """
        path = EXAMPLES / 'temporal' / f'{example}.model'
        output = cli_output('prove', str(path))
        assert f'PROVED goal {goal}\n  support: {support}\n' in output


# !SECTION
