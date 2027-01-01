"""
:mod:`modellang_core.runtime.execution` module.

Run validated commands and proofs in program order.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ..language.validation import Prepared, prepare
from ..logic.horn import (
    Atom,
    Command,
    Index,
    Proof,
    Rule,
    close,
    counterexample,
    opposite,
    substitute,
    variables,
    verify,
)
from ..presentation.rendering import render
from ..reasoning.binding import project
from . import reporting

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

    from ..logic.proofs.prover import Prover

# SECTION: FUNCTIONS


def execute_commands(
    facts: dict[Atom, str],
    rules: list[Rule],
    commands: list[Command],
    base: Proof,
    index: Index,
    prover: Prover | None,
) -> bool:
    """
    Execute pending queries and proofs and track overall success.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    commands : sequence
        Pending operations in source order.
    base : object
        Starting context for the operation.
    index : object
        Lookup structure for derived facts.
    prover : Prover
        Reasoning context with the current premises.

    Returns
    -------
    bool
        Whether the requested checks succeeded.
    """
    ok = True
    for command in commands:
        if command[0] == 'select':
            arg = command[1]
            reporting.heading(arg)
            cols, body = arg
            reporting.rows(project(cols, body, index, prover))
            continue
        if command[0] == 'theorem':
            theorem = command[1]
            if prover:
                ok = prove(prover, 'theorem', theorem.name, prover.rule(theorem)) and ok
                continue
            # @ cannot occur in source, so these constants are arbitrary and fresh.
            fresh = {v: '@' + v[1:] for v in variables(theorem.body)}
            local = facts.copy()
            for a in theorem.body:
                local.setdefault(substitute(a, fresh), 'assumption')
            proof, _ = close(local, rules)
            verify(proof, local, rules)
            goal, title = substitute(theorem.head, fresh), str(theorem)
        else:
            goal = command[1]
            title = render(goal)
            if prover:
                ok = prove(prover, 'goal', title, prover.atom(goal, {})) and ok
                continue
            proof = base
        if goal in proof:
            reporting.derivation('PROVED', title, proof, (goal,))
        else:
            witness = (
                counterexample(index, command[1])
                if command[0] == 'theorem'
                else (opposite(goal),)
                if opposite(goal) in base
                else None
            )
            reporting.derivation(
                'DISPROVED' if witness else 'UNKNOWN',
                title,
                base,
                witness or (),
            )
            ok = False
    return ok


def execute_prepared(
    prepared: Prepared,
    *,
    check_only: bool = False,
    prove_only: bool = False,
) -> bool:
    """
    Run a validated program without reparsing editor buffers.

    Parameters
    ----------
    prepared : Prepared
        Request-local state, including the verified Horn index.
    check_only : bool, optional
        Stop after reporting validation.
    prove_only : bool, optional
        Skip evaluations and selections.

    Returns
    -------
    bool
        Whether all obligations succeeded, including those before failures.
    """
    ok = reporting.report(prepared, check_only=check_only, prove_only=prove_only)
    if check_only:
        return ok
    _, facts, rules, commands = prepared.program
    if prove_only:
        commands = [cmd for cmd in commands if cmd[0] != 'select']
    prover = prepared.prover
    if prover:
        for goal in prover.goals:
            ok = prove(prover, *goal) and ok
    # Run every command even if an earlier obligation failed.
    return (
        execute_commands(
            facts,
            rules,
            commands,
            prepared.proof,
            prepared.index,
            prover,
        )
        and ok
    )


def prove(
    prover: Prover,
    kind: str,
    label: str,
    expr: z3.BoolRef,
) -> bool:
    """
    Report the proof outcome and indicate whether the claim holds.

    Parameters
    ----------
    prover : Prover
        Solver and proof plans for this program.
    kind : str
        Category of declaration or operation.
    label : str
        Name used to identify the statement in reports.
    expr : z3.BoolRef
        Solver expression for the current obligation.

    Returns
    -------
    bool
        Whether the solver established the claim.
    """
    plan = prover.plans.get(label)
    if plan == 'automatic':
        from ..logic.proofs.search import solve

        report = solve(prover, kind, label, expr)
        reporting.search(report)
        if report['status'] != 'PROVED':
            return False
        if kind in ('lemma', 'theorem'):
            prover.add(kind + ' ' + label, expr)
        return True
    if plan is not None:
        from ..logic.proofs import strategies

        return strategies.verify(prover, kind, label, expr, plan, emit=print)
    status, detail = prover.verdict(expr)
    if status == 'REFUTED' and kind == 'goal':
        status = 'DISPROVED'
    reporting.verdict(status, kind, label, detail)
    if status == 'PROVED' and kind == 'lemma':
        prover.add('lemma ' + label, expr)
    return status == 'PROVED'


def run(
    source: str,
    path: Path | None = None,
    check_only: bool = False,
    *,
    prove_only: bool = False,
) -> bool:
    """
    Validate an ontology and print the requested results.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.
    check_only : bool, optional
        Stop after checking consistency.
    prove_only : bool, optional
        Require proof obligations and suppress unrelated output.

    Returns
    -------
    bool
        Whether the requested checks and proof obligations succeeded.

    Raises
    ------
    ValueError
        If validation or execution fails.
    """
    return execute_prepared(
        prepare(source, path),
        check_only=check_only,
        prove_only=prove_only,
    )


# !SECTION
