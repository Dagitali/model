"""
:mod:`tests.unit.analogy.test_u_verification` module.

Check uncertain verification outcomes.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.analogy import transfer_analogy, verification
from tests.support.analogy import PLAN

# SECTION: TESTS


class TestVerification:
    """Check uncertain verification outcomes."""

    def test_unknown_antecedent(self: Self) -> None:
        """Require a feasible antecedent even when both claims are proved."""
        with patch.object(verification, 'nonvacuous', return_value='unknown'):
            report, _ = verification.read_plan(PLAN)
            assert report['mapping_status'] == 'VERIFIED'
            assert report['status'] == 'BLOCKED'
            assert 'target antecedent unknown' in report['transfers'][0]['reasons']
            with pytest.raises(ValueError, match='transfer blocked'):
                transfer_analogy(PLAN)

    def test_unknown_proof(self: Self) -> None:
        """Block an inconclusive solver response before overlay generation."""
        unknown = dict(status='UNKNOWN', method='solver', selected=[], reason='timeout')
        with patch('modellang_core.logic.proofs.search.solve', return_value=unknown):
            report, _ = verification.read_plan(PLAN)
            assert report['mapping_status'] == 'UNVERIFIED'
            assert report['status'] == 'BLOCKED'
            with pytest.raises(ValueError, match='transfer blocked'):
                transfer_analogy(PLAN)


# !SECTION
