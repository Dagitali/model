"""
:mod:`modellang_core.logic.proofs.strategies` module.

Compile proof plans and verify local obligations against the linked theory.
"""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType
from typing import TYPE_CHECKING, Any, Protocol, Self

from ...kernel import require
from ...language.source import Node
from ...math.expressions import Expression

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

    from ...language.records import Module

# SECTION: TYPE ALIASES

type Plan = tuple[
    str,
    z3.BoolRef | None,
    list[str],
    list[z3.BoolRef],
    list[tuple[str, z3.BoolRef]],
    z3.BoolRef,
]

# !SECTION


# SECTION: CONSTANTS


METHODS = {'direct', 'contradiction', 'contraposition', 'induction'}


# !SECTION


# SECTION: PROTOCOLS


class ProofContext(Protocol):
    """Expose the solver state and premise operations needed by strategies."""

    z: ModuleType
    solver: z3.Solver
    math_values: dict[str, Any]

    def add(
        self: Self,
        label: str,
        expr: z3.BoolRef,
    ) -> None:
        """
        Register a proved lemma as a tracked premise.

        Parameters
        ----------
        label : str
            Source label for the premise.
        expr : z3.BoolRef
            Proved formula.
        """
        ...

    def try_unsat(
        self: Self,
        expr: z3.BoolRef,
    ) -> tuple[bool | None, str]:
        """
        Check an obligation in a temporary solver scope.

        Parameters
        ----------
        expr : z3.BoolRef
            Constraint to test against the premises.

        Returns
        -------
        tuple
            Verdict and explanation, with None for solver uncertainty.
        """
        ...


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _numeric_claim(
    tree: tuple[Any, ...],
) -> tuple[str, str, tuple[Any, ...]] | None:
    """
    Unpack a universally quantified numeric proposition.

    Parameters
    ----------
    tree : tuple
        Parsed formula from the linked module.

    Returns
    -------
    tuple or None
        Bound variable, numeric domain, and predicate when applicable.
    """
    match tree:
        case 'math', ('∀', variable, ('type', domain), predicate) if domain in (
            'Natural',
            'Integer',
            'Real',
        ):
            return variable, domain, predicate
    return None


# !SECTION


# SECTION: FUNCTIONS


def build(
    prover: ProofContext,
    tree: tuple[Any, ...],
    goal: z3.BoolRef,
    plan: dict[str, Any],
) -> Plan:
    """
    Build the assumptions and obligations for a proof strategy.

    Parameters
    ----------
    prover : ProofContext
        Reasoning context with the current premises.
    tree : object
        Parsed expression to traverse.
    goal : z3.ExprRef
        Solver expression for the current obligation.
    plan : object
        Requested strategy or execution plan.

    Returns
    -------
    tuple
        Method, initial context, assumptions, and obligations.
    """
    from ...math.expressions.evaluation import evaluate

    z = prover.z
    method = plan['method']
    assumptions = []
    obligations = []
    intro = []
    base = None

    def formula(
        t: tuple[Any, ...],
        env: dict[str, z3.ExprRef],
    ) -> z3.BoolRef:
        """
        Translate a strategy expression using local bindings.

        Parameters
        ----------
        t : tuple
            Parsed expression with its operator and operands.
        env : dict
            Current bindings for variables.

        Returns
        -------
        z3.ExprRef
            Solver constraint for the statement.
        """
        value = evaluate(t, prover.math_values, env, z)
        if isinstance(value, bool):
            return z.BoolVal(value)
        require(z.is_bool(value), 'proof steps must be propositions')
        return value

    if numeric := _numeric_claim(tree):
        v, domain, predicate = numeric
        sort = z.RealSort() if domain == 'Real' else z.IntSort()
        x = z.Const(v, sort)
        kind = {
            'Real': 'real number',
            'Natural': 'natural number',
            'Integer': 'integer',
        }[domain]
        intro.append(f'Let {v} be an arbitrary {kind}.')
        if domain == 'Natural':
            assumptions.append(x >= 0)
        claim = formula(predicate, {v: x})
        if method in ('induction', 'structural_induction'):
            base = formula(predicate, {v: z.IntVal(0)})
        if method == 'induction':
            assumptions.append(claim)
            claim = formula(predicate, {v: x + 1})
        elif method == 'structural_induction':
            y = z.FreshInt('right')
            intro.append(
                'Construct a binary tree from two subtrees of '
                'arbitrary nonnegative sizes.',
            )
            assumptions.extend([y >= 0, claim, formula(predicate, {v: y})])
            claim = formula(predicate, {v: x + y + 1})
        if method == 'cases':
            obligations.append(('Zero case', z.Implies(x == 0, claim)))
            claim = z.Implies(x != 0, claim)
        for text, t in plan['steps']:
            obligations.append((text, formula(t, {v: x})))
    else:
        claim = goal
        if z.is_quantifier(goal) and goal.is_forall():
            symbols = [
                z.Const(str(goal.var_name(i)), goal.var_sort(i))
                for i in range(goal.num_vars())
            ]
            intro.append('Take arbitrary ' + ', '.join(map(str, symbols)) + '.')
            claim = z.substitute_vars(goal.body(), *reversed(symbols))
            if z.is_implies(claim) and z.is_true(claim.arg(0)):
                claim = claim.arg(1)
    if method == 'contraposition':
        require(z.is_implies(claim), 'contraposition requires an implication')
        assumptions.append(z.Not(claim.arg(1)))
        claim = z.Not(claim.arg(0))
    elif method == 'contradiction':
        assumptions.append(z.Not(claim))
        claim = z.BoolVal(False)
    elif method == 'direct' and z.is_implies(claim):
        assumptions.append(claim.arg(0))
        claim = claim.arg(1)
    return method, base, intro, assumptions, obligations, claim


def collect(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register proof strategies with their target declarations.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.
    """
    module.plans = {}
    if 'strategies' not in blocks:
        return
    goals = {
        name: tree
        for kind, name, tree in module.formulas
        if kind in ('lemma', 'theorem')
    }
    for key, value, node in blocks['strategies'].mapping():
        name = module.namespace + '.' + key
        node.check(name in goals, 'strategy requires a named formula lemma or theorem')
        tree = goals[name]
        steps = []
        if value:
            method = value
        else:
            cfg = {k: (v, n) for k, v, n in node.mapping()}
            node.check(cfg.keys() == {'method', 'steps'}, 'expected method and steps')
            method = cfg['method'][0]
            steps = cfg['steps'][1].children
            node.check(steps, 'expected an indented list of steps')
        node.check(
            method in METHODS
            or (method == 'automatic' and module.minor >= 24 and bool(value))
            or (module.minor >= 10 and method in {'cases', 'structural_induction'}),
            'unknown proof strategy',
        )
        numeric = _numeric_claim(tree)
        if method in ('structural_induction', 'cases'):
            node.check(
                numeric and not steps,
                'use a numeric universal claim without extra steps',
            )
        if method in ('induction', 'structural_induction'):
            node.check(
                numeric and numeric[1] == 'Natural',
                'induction needs a universal Natural claim',
            )
        if steps and not numeric:
            node.fail('steps require a numeric universal claim')
        bindings = [numeric[0]] if numeric else []
        parsed = []
        for step in steps:
            step.check(step.leaf().startswith('- '), 'expected - followed by a claim')
            source = step.text[2:]
            parsed.append((source, Expression(source, module, bindings).parse()))
        module.plans[name] = {'method': method, 'steps': parsed}


def verify(
    prover: ProofContext,
    kind: str,
    label: str,
    goal: z3.BoolRef,
    plan: Plan,
    emit: Callable[[str], None],
) -> bool:
    """
    Replay the strategy and record whether every obligation holds.

    Parameters
    ----------
    prover : ProofContext
        Reasoning context with the current premises.
    kind : str
        Category of declaration or operation.
    label : str
        Name used to identify the statement in reports.
    goal : z3.ExprRef
        Solver expression for the current obligation.
    plan : object
        Requested strategy or execution plan.
    emit : Callable
        Receive each step and the final verdict in replay order.

    Returns
    -------
    bool
        Whether the plan established the target.
    """
    z = prover.z
    method, base, intro, assumptions, steps, claim = plan
    emit(f'{method.upper()} {label}')
    number = 0
    interrupted = False

    def attempt() -> bool:
        """
        Try the current proof plan and record its outcome.

        Returns
        -------
        bool
            Whether the candidate method succeeded.
        """
        if base is not None and not check(f'Base case at 0: {pretty(base)}', base):
            return False
        for text in intro:
            line(text)
        for i, assumption in enumerate(assumptions):
            title = (
                'Induction hypothesis' if method == 'induction' and i == 1 else 'Assume'
            )
            line(f'{title}: {pretty(assumption)}')
            prover.solver.add(assumption)
        for text, obligation in steps:
            if not check(text, obligation):
                return False
            prover.solver.add(obligation)
        action = {
            'direct': 'Conclusion',
            'cases': 'Nonzero case',
            'structural_induction': 'Binary constructor case',
            'induction': 'Successor case',
            'contraposition': 'Contrapositive conclusion',
            'contradiction': 'Contradiction',
        }[method]
        summary = (
            f'{action}: {pretty(claim)}'
            if method != 'contradiction'
            else 'No assignment satisfies the assumptions'
        )
        if not check(summary, claim):
            return False
        if method == 'induction':
            line(
                'The base and successor cases establish the claim for '
                'every natural number.',
            )
        if method == 'contradiction':
            line('The negated claim is inconsistent with the premises.')
        if method == 'contraposition':
            line('The contrapositive is equivalent to the original implication.')
        return True

    def check(
        description: str,
        expression: z3.BoolRef,
    ) -> bool:
        """
        Verify a named obligation in the active solver.

        Parameters
        ----------
        description : str
            Label for the proof obligation.
        expression : z3.ExprRef
            Obligation to check in the solver.

        Returns
        -------
        bool
            Whether the current context proves the claim.
        """
        nonlocal interrupted
        ok, why = prover.try_unsat(z.Not(expression))
        interrupted = ok is None
        if ok:
            line(f'{description} [checked by Z3]')
            return True
        status = 'INCONCLUSIVE' if ok is None else 'NOT ESTABLISHED'
        line(f'{description} [{status}]' + (f' {why}' if why else ''))
        return False

    def line(
        msg: str,
    ) -> None:
        """
        Append a line to the strategy report.

        Parameters
        ----------
        msg : str
            Diagnostic to report when the check fails.
        """
        nonlocal number
        number += 1
        emit(f'  {number}. {msg}')

    def pretty(
        expr: z3.ExprRef,
    ) -> str:
        """
        Render a solver expression in MODEL notation.

        Parameters
        ----------
        expr : z3.ExprRef
            Solver expression for the current obligation.

        Returns
        -------
        str
            Formatted expression for the proof report.
        """
        if z.is_not(expr):
            inner = expr.arg(0)
            if z.is_not(inner):
                return pretty(inner.arg(0))
            if z.is_eq(inner):
                return pretty(inner).replace(' = ', ' ≠ ', 1)
        return (
            str(expr)
            .replace(' == ', ' = ')
            .replace('>=', '≥')
            .replace('<=', '≤')
            .replace('%', ' mod ')
        )

    with prover.solver:
        success = attempt()
    if success:
        emit(f'PROVED {kind} {label}')
        if kind == 'lemma':
            prover.add('lemma ' + label, goal)
    elif interrupted:
        emit(f'INCONCLUSIVE {kind} {label}')
    else:
        refuted, reason = prover.try_unsat(goal)
        if refuted is None:
            emit(f'INCONCLUSIVE {kind} {label} ({reason})')
        else:
            emit(('REFUTED' if refuted else 'UNPROVED') + f' {kind} {label}')
    return success


# !SECTION
