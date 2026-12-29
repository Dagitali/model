"""
:mod:`modellang_core.logic.proofs.solver` module.

Check signed claims and recover premise labels from a caller's Z3 solver.
"""

from __future__ import annotations

from itertools import islice, product
from types import ModuleType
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


def countermodel(
    model: z3.ModelRef,
    claim: z3.BoolRef,
) -> str:
    """
    Show a bounded projection of a model satisfying the negated claim.

    Parameters
    ----------
    model : z3.ModelRef
        Satisfying interpretation returned by the full premise check.
    claim : z3.BoolRef
        Tested expression with leading universal binders opened.

    Returns
    -------
    str
        Ground observations or an empty string outside the supported fragment.
    """
    import z3

    names: dict[int, str] = {}
    observations: dict[str, bool] = {}

    def term(
        value: z3.ExprRef,
    ) -> str:
        """
        Label equal witness values consistently within this model.

        Parameters
        ----------
        value : z3.ExprRef
            Ground argument or scalar literal.

        Returns
        -------
        str
            Source name, local witness identifier, or scalar value.
        """
        if str(value.sort()) != 'Individual':
            return str(model.eval(value, model_completion=True)).lower()
        if str(value).startswith('individual:'):
            return str(value).removeprefix('individual:')
        key = model.eval(value, model_completion=True).get_id()
        return names.setdefault(key, f'@{len(names) + 1}')

    pending = [claim]
    # Quantified subexpressions can have large Cartesian products. Sample
    # only the solver's actual domain, without changing the verdict.
    remaining = 12
    while pending and len(observations) < 12:
        atom = pending.pop()
        if z3.is_quantifier(atom):
            sorts = [atom.var_sort(i) for i in range(atom.num_vars())]
            if remaining and all(str(sort) == 'Individual' for sort in sorts):
                domain = model.get_universe(sorts[0]) or [z3.FreshConst(sorts[0])]
                for values in islice(product(domain, repeat=len(sorts)), remaining):
                    pending.append(z3.substitute_vars(atom.body(), *values))
                    remaining -= 1
            continue
        if atom.decl().name().startswith(('class:', 'predicate:')):
            label = atom.decl().name().split(':', 1)[1]
            key = f'{label}({', '.join(map(term, atom.children()))})'
        elif z3.is_eq(atom) and str(atom.arg(0).sort()) == 'Individual':
            key = '(' + ' = '.join(map(term, atom.children())) + ')'
        else:
            pending.extend(reversed(atom.children()))
            continue
        truth = model.eval(atom, model_completion=True)
        if z3.is_true(truth) or z3.is_false(truth):
            observations[key] = z3.is_true(truth)
    if not observations:
        return ''
    summary = ', '.join(f'{k} = {str(v).lower()}' for k, v in observations.items())
    return (
        f'Countermodel: {summary}. The premises also allow the claim to be true. '
        'The opposite has not been proved either.'
    )


def flatten(
    z: ModuleType,
    expr: z3.BoolRef,
) -> list[z3.BoolRef]:
    """
    Flatten nested conjunctions into individual obligations.

    Parameters
    ----------
    z : module
        Solver bindings for symbolic operations.
    expr : z3.ExprRef
        Solver expression being examined.

    Returns
    -------
    list
        Conjuncts in traversal order.
    """
    if z.is_and(expr):
        return [a for child in expr.children() for a in flatten(z, child)]
    return [expr]


def instantiate(
    z: ModuleType,
    rule: z3.BoolRef,
    target: z3.BoolRef,
    *,
    bindings: dict[str, str] | None = None,
) -> list[z3.BoolRef] | None:
    """
    Match a quantified head and instantiate the remaining premises.

    Parameters
    ----------
    z : module
        Solver bindings for symbolic operations.
    rule : z3.ExprRef
        Quantified solver expression to instantiate.
    target : z3.ExprRef
        Solver expression being examined.
    bindings : dict, optional
        Collect the variable substitutions for a matched conclusion.

    Returns
    -------
    list or None
        Instantiated premises, or None if matching failed.
    """
    if not (z.is_quantifier(rule) and rule.is_forall()):
        return None
    body = rule.body()
    head = body.arg(1) if z.is_implies(body) else body
    if not (
        z.is_app(head)
        and z.is_app(target)
        and head.decl() == target.decl()
        and head.decl().kind() == z.Z3_OP_UNINTERPRETED
    ):
        return None
    values: dict[int, z3.ExprRef] = {}
    for a, b in zip(head.children(), target.children(), strict=False):
        if z.is_var(a):
            idx = z.get_var_index(a)
            if not values.setdefault(idx, b).eq(b):
                return None
        elif not a.eq(b):
            return None
    if len(values) != rule.num_vars():
        return None
    if bindings is not None:
        for i in range(rule.num_vars()):
            value = values[rule.num_vars() - 1 - i]
            bindings[str(rule.var_name(i))] = str(value).removeprefix('individual:')
    if not z.is_implies(body):
        return []
    return flatten(
        z,
        z.substitute_vars(body.arg(0), *(values[i] for i in range(len(values)))),
    )


def open_universal(
    claim: z3.BoolRef,
) -> z3.BoolRef:
    """
    Expose witnesses when testing the negation of an individual universal.

    Parameters
    ----------
    claim : z3.BoolRef
        Closed goal before negation.

    Returns
    -------
    z3.BoolRef
        Body with fresh constants, equisatisfiable under negation only.
    """
    import z3

    while z3.is_quantifier(claim) and claim.is_forall():
        sorts = [claim.var_sort(i) for i in range(claim.num_vars())]
        if any(str(sort) != 'Individual' for sort in sorts):
            break
        values = [z3.FreshConst(sort, 'witness') for sort in sorts]
        claim = z3.substitute_vars(claim.body(), *reversed(values))
    return claim


# !SECTION
