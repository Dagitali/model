"""
:mod:`tests.unit.logic.proofs.test_u_prover` module.

Test handling of inconclusive premise checks.
"""

from collections.abc import Callable
from typing import Self
from unittest.mock import Mock

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.logic.proofs.prover import Prover
from modellang_core.syntax import parse

# SECTION: TESTS


class TestPremiseConsistency:
    """Exercise premise consistency."""

    def test_unknown_result(self: Self) -> None:
        """Report solver uncertainty without accepting the premises."""
        _, facts, rules, _ = parse('ontology: Example\nversion: 1\n')
        prover = Prover(facts, rules)
        prover.solver = Mock()
        prover.solver.check.return_value = z3.unknown
        prover.solver.reason_unknown.return_value = 'timeout'
        check: Callable[[], None] = prover.consistent
        with pytest.raises(ValueError, match='inconclusive: timeout'):
            check()


# !SECTION
