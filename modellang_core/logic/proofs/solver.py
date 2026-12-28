"""
:mod:`modellang_core.logic.proofs.solver` module.

Check signed claims and recover premise labels from a caller's Z3 solver.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

# SECTION: FUNCTIONS


def check_claim(
    solver: z3.Solver,
    labels: dict[str, str],
    claim: z3.BoolRef,
) -> tuple[str, list[str]]:
    """
    Test both polarities without retaining temporary assumptions.

    Parameters
    ----------
    solver : z3.Solver
        Solver with consistent premises.
    labels : dict
        Source labels indexed by tracking symbol.
    claim : z3.BoolRef
        Proposition to decide.

    Returns
    -------
    tuple
        Verdict with supporting premises for a proof or refutation, the
        first solver reason for INCONCLUSIVE, or no details for UNKNOWN.
    """
    import z3

    reasons: list[str] = []
    for condition, status in ((z3.Not(claim), 'PROVED'), (claim, 'REFUTED')):
        with solver:
            solver.add(condition)
            result = solver.check()
            if result == z3.unsat:
                return status, core_labels(solver, labels)
            if result == z3.unknown and not reasons:
                reasons.append(solver.reason_unknown())
    return ('INCONCLUSIVE', reasons) if reasons else ('UNKNOWN', [])


def core_labels(
    solver: z3.Solver,
    labels: dict[str, str],
) -> list[str]:
    """
    Recover source labels for the last unsatisfiable check.

    Parameters
    ----------
    solver : z3.Solver
        Solver still in the scope of the check.
    labels : dict
        Source labels indexed by tracking symbol.

    Returns
    -------
    list of str
        Supporting premises in stable order.
    """
    return sorted(labels[str(key)] for key in solver.unsat_core())


# !SECTION
