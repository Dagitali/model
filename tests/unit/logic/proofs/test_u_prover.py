"""
:mod:`tests.unit.logic.proofs.test_u_prover` module.

Test handling of inconclusive premise checks.
"""

from collections.abc import Callable
from typing import Self
from unittest.mock import Mock, patch

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core.language.syntax import parse
from modellang_core.logic.proofs.prover import Prover

# SECTION: TESTS


class TestPremiseConsistency:
    """Exercise premise consistency."""

    def test_empty_class_timeout(self: Self) -> None:
        """Treat an undecided witness probe as inconclusive and pop it."""
        _, facts, rules, _ = parse('ontology: T\nversion: 1\nclasses:\n  - X\n')
        prover = Prover(facts, rules)
        prover.consistent()
        with (
            patch.object(prover.solver, 'check', return_value=z3.unknown),
            patch.object(prover.solver, 'reason_unknown', return_value='timeout'),
        ):
            assert prover.class_conflicts() == [
                'INCONCLUSIVE checking T.X for emptiness: timeout',
            ]
        assert prover.solver.num_scopes() == 0
        assert prover.class_conflicts() == []

    @pytest.mark.parametrize('first', [True, False])
    @pytest.mark.parametrize('reason', ['timeout', 'canceled'])
    def test_timeout(
        self: Self,
        first: bool,
        reason: str,
    ) -> None:
        """
        Discard tentative observations when either check times out.

        Parameters
        ----------
        first : bool
            Interrupt the countermodel check or the opposite check.
        reason : str
            Solver explanation for the interruption.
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
            patch.object(solver, 'reason_unknown', return_value=reason),
        ):
            assert prover.verdict(goal) == (
                'INCONCLUSIVE',
                f'{reason} (solver limit 5000 ms)',
            )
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
