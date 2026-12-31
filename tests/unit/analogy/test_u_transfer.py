"""
:mod:`tests.unit.analogy.test_u_transfer` module.

Check target-only proof replay.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.analogy.transfer import transfer_analogy
from tests.support.analogy import PLAN

# SECTION: TESTS


class TestTransfer:
    """Check target-only proof replay."""

    @pytest.mark.parametrize(
        'results',
        [
            [],
            [{'name': 'Transferred.rooted', 'status': 'PROVED'}],
            [
                {'name': 'Transferred.living_tree', 'status': 'PROVED'},
                {'name': 'Transferred.rooted', 'status': 'UNKNOWN'},
            ],
        ],
        ids=['empty', 'missing', 'inconclusive'],
    )
    def test_incomplete_replay(
        self: Self,
        results: list[dict[str, str]],
    ) -> None:
        """
        Require positive evidence for every exported theorem.

        Parameters
        ----------
        results : list
            Simulated target-only proof reports.
        """
        with patch(
            'modellang_core.logic.proofs.search.run_search',
            return_value=results,
        ):
            with pytest.raises(ValueError, match='target-only recheck failed'):
                transfer_analogy(PLAN)


# !SECTION
