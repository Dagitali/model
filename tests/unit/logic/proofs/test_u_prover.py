"""
:mod:`tests.unit.logic.proofs.test_u_prover` module.

Test handling of inconclusive premise checks.
"""

from collections.abc import Callable
from typing import Self
from unittest.mock import Mock, patch

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.logic.proofs.prover import Prover
from modellang_core.syntax import parse

# SECTION: TESTS


class TestPremiseConsistency:
    """Exercise premise consistency."""

    @pytest.mark.parametrize('first', [True, False])
    def test_timeout(
        self: Self,
        first: bool,
    ) -> None:
        """
        Discard tentative observations when either check times out.

        Parameters
        ----------
        first : bool
            Interrupt the countermodel check or the opposite check.
        """
        _, facts, rules, _ = parse(
            'ontology: T\nversion: 1\nclasses:\n  - A\nindividuals:\n  - a\n',
        )
        prover = Prover(facts, rules)
        goal = prover.atom(('isa', 'T.a', 'T.A'), {})
        solver = prover.solver
        check = solver.check
        outcomes = iter([True] if first else [False, True])
        with (
            patch.object(
                solver,
                'check',
                side_effect=lambda: z3.unknown if next(outcomes) else check(),
            ),
            patch.object(solver, 'reason_unknown', return_value='timeout'),
        ):
            assert prover.verdict(goal) == ('INCONCLUSIVE', 'timeout')
        assert solver.num_scopes() == 0
        assert prover.verdict(goal)[0] == 'UNKNOWN'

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
