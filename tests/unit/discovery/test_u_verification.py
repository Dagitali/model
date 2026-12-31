"""
:mod:`tests.unit.discovery.test_u_verification` module.

Check inconclusive discovery results.
"""

from typing import Any, Self
from unittest.mock import Mock

from modellang_core.discovery.verification import check_goal

# SECTION: TESTS


class TestGoalVerification:
    """Keep solver uncertainty distinct from a counterexample."""

    def test_timeout(self: Self) -> None:
        """An inconclusive check cannot refute a candidate."""
        prover = Mock()
        prover.try_unsat.return_value = (False, 'timeout')
        row: dict[str, Any] = {}
        check_goal(prover, ('bool', True), row, {})
        assert row == {'status': 'UNKNOWN', 'attempt': 'timeout'}


# !SECTION
