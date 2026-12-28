"""
:mod:`tests.unit.logic.test_u_prover` module.

Test handling of inconclusive premise checks.
"""

from collections.abc import Callable
from typing import Self
from unittest.mock import Mock, patch

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.logic.prover import Prover, check_claim
from modellang_core.syntax import parse

# SECTION: TESTS


class TestClaimScope:
    """Keep temporary checks independent on a reusable solver."""

    def test_error_restores_scope(self: Self) -> None:
        """Restore the original assertions even when core lookup fails."""
        solver = z3.Solver()
        claim = z3.Bool('claim')
        solver.assert_and_track(claim, 'source')
        with pytest.raises(KeyError, match='source'):
            check_claim(solver, {}, claim)
        assert solver.num_scopes() == 0
        assert solver.check() == z3.sat

    @pytest.mark.parametrize(
        ('first', 'second'),
        [(z3.unknown, z3.unknown), (z3.sat, z3.unknown), (z3.unknown, z3.sat)],
    )
    def test_inconclusive(
        self: Self,
        first: z3.CheckSatResult,
        second: z3.CheckSatResult,
    ) -> None:
        """
        Preserve uncertainty without reading an unsatisfiable core.

        Parameters
        ----------
        first, second : z3.CheckSatResult
            Solver responses for the negated claim and the claim.
        """
        solver = z3.Solver()
        with (
            patch.object(solver, 'check', side_effect=[first, second]),
            patch.object(solver, 'reason_unknown', return_value='timeout'),
            patch.object(solver, 'unsat_core') as core,
        ):
            status, details = check_claim(solver, {}, z3.Bool('claim'))
        assert status == 'INCONCLUSIVE'
        assert details == ['timeout']
        core.assert_not_called()
        assert solver.num_scopes() == 0

    def test_refutation_after_timeout(self: Self) -> None:
        """Allow a decisive second check to refute the claim."""
        solver = z3.Solver()
        claim = z3.Bool('claim')
        solver.assert_and_track(z3.Not(claim), 'negative')
        with (
            patch.object(solver, 'check', side_effect=[z3.unknown, z3.unsat]),
            patch.object(solver, 'reason_unknown', return_value='timeout'),
            patch.object(solver, 'unsat_core', return_value=[z3.Bool('negative')]),
        ):
            result = check_claim(solver, {'negative': 'Premise'}, claim)
        assert result == ('REFUTED', ['Premise'])
        assert solver.num_scopes() == 0
        assert solver.check() == z3.sat

    def test_reused_solver(self: Self) -> None:
        """Preserve premise labels and scope across opposite claims."""
        solver = z3.Solver()
        a, b = z3.Bools('a b')
        solver.assert_and_track(a, 'a_fact')
        solver.assert_and_track(z3.Implies(a, b), 'implication')
        labels = {'a_fact': 'Premise', 'implication': 'Implication'}
        support = ['Implication', 'Premise']
        assert check_claim(solver, labels, b) == ('PROVED', support)
        assert check_claim(solver, labels, z3.Not(b)) == ('REFUTED', support)
        assert check_claim(solver, labels, z3.Bool('c')) == ('UNKNOWN', [])
        assert solver.num_scopes() == 0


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
