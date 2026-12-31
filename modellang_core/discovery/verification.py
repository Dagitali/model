"""
:mod:`modellang_core.discovery.verification` module.

Check proposed statements and report individual counterexamples.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..logic.horn import Proof
    from ..logic.proofs.prover import Prover

# SECTION: FUNCTIONS


def check_goal(
    prover: Prover,
    tree: tuple[Any, ...],
    row: dict[str, Any],
    base: Proof,
) -> None:
    """
    Check a proposed goal and record its proof outcome.

    Parameters
    ----------
    prover : Prover
        Reasoning context with the current premises.
    tree : tuple
        Parsed conjecture passed to the prover.
    row : dict
        Candidate record updated with the verdict and evidence.
    base : dict
        Inferred facts available before testing the conjecture.
    """
    z = prover.z
    expr = prover.formula(tree, {})
    yes, why = prover.try_unsat(z.Not(expr))
    if yes:
        row.update(
            status='REDUNDANT' if row.get('direct') else 'PROVED',
            attempt='negation unsatisfiable',
            dependencies=why,
        )
        return
    no, other = prover.try_unsat(expr)
    if not no:
        row.update(
            status='UNKNOWN',
            attempt=why or other or 'both truth values consistent',
        )
        return
    row.update(status='REFUTED', attempt='statement unsatisfiable', dependencies=other)
    if tree[0] == '∀' and len(tree[1]) == 1:
        for name, x in sorted(prover.constants.items()):
            case = prover.formula(tree[2], {tree[1][0]: x})
            if prover.try_unsat(case)[0]:
                row['counterexample'] = dict(
                    individual=name,
                    facts=[list(atom) for atom in sorted(base) if atom[1] == name],
                )
                break


# !SECTION
