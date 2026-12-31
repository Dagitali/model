"""
:mod:`tests.integration.storage.test_i_limits` module.

Compare limits across stored queries and discovery.
"""

from typing import Self

import pytest

from modellang_core import Database
from tests import EXAMPLES

# SECTION: TESTS


class TestLimits:
    """Apply the same caps during planning and execution."""

    @pytest.mark.parametrize(
        'statement',
        [
            'SELECT ?x FROM Geometry WHERE ?x is_a Rectangle',
            'DISCOVER ALL FROM Geometry',
        ],
        ids=['select', 'discover'],
    )
    @pytest.mark.parametrize('plan', [True, False], ids=['plan', 'execute'])
    def test_limits(
        self: Self,
        statement: str,
        plan: bool,
    ) -> None:
        """
        Compare capped results and reject out-of-range requests.

        Parameters
        ----------
        statement : str
            Query without its limit clause.
        plan : bool
            Request a plan instead of the stored results.
        """
        with Database(':memory:') as db:
            db.load((EXAMPLES / 'discovery/geometry.model').read_text(encoding='utf8'))
            for limit in (0, 1_000_001):
                with pytest.raises(ValueError, match=r'^LIMIT must be 1\.\.1000000$'):
                    db.query(f'{statement} LIMIT {limit}', plan=plan)
            small = db.query(statement + ' LIMIT 0001', plan=plan)
            large = db.query(statement + ' LIMIT 1000000', plan=plan)
            if plan:
                assert 'plan' in small and 'plan' in large
            else:
                assert len(large['rows']) > 1
                assert small['rows'] == large['rows'][:1]


# !SECTION
