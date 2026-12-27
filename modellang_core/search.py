"""
:mod:`modellang_core.search` module.

Search for proofs within explicit bounds.

Notes
-----
Generated steps leave the input ontology unchanged.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any, NotRequired, Self, TypedDict

from .logic.horn import Program, render, required_steps

if TYPE_CHECKING:
    import z3

    from .logic.prover import Prover

# SECTION: FUNCTIONS (1 of 2)


def symbols(
    z: ModuleType,
    expr: z3.ExprRef,
) -> set[z3.FuncDeclRef]:
    """
    Collect the individual constants and predicates in a formula.

    Parameters
    ----------
    z : module
        Solver bindings for symbolic operations.
    expr : z3.ExprRef
        Solver expression being examined.

    Returns
    -------
    set
        Nonlogical symbols appearing in the goal.
    """
    result = set()
    pending = [expr]
    seen = set()
    while pending:
        t = pending.pop()
        if t.get_id() in seen:
            continue
        seen.add(t.get_id())
        if z.is_quantifier(t):
            pending.append(t.body())
        elif z.is_app(t):
            if t.decl().kind() == z.Z3_OP_UNINTERPRETED:
                result.add(t.decl())
            pending.extend(t.children())
    return result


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

    Returns
    -------
    list or None
        Instantiated premises, or None if matching failed.
    """
    if not (z.is_quantifier(rule) and rule.is_forall()):
        return None
    body = rule.body()
    if not z.is_implies(body):
        return None
    head = body.arg(1)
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
    return flatten(
        z,
        z.substitute_vars(body.arg(0), *(values[i] for i in range(len(values)))),
    )


# !SECTION


# SECTION: ERRORS


class Limit(Exception):
    """Signal exhaustion of the available proof search budget."""

    pass


# !SECTION


# SECTION: CLASSES


class _SearchStep(TypedDict):
    """Record a checked claim, its premises, and local assumptions."""

    role: str
    claim: str
    using: list[str]
    id: NotRequired[str]
    assumptions: NotRequired[list[str]]


class Search:
    """Try candidate proof strategies within a shared resource budget."""

    def __init__(
        self: Self,
        prover: Prover,
        goal: z3.BoolRef,
        budget: int,
    ) -> None:
        """
        Initialize the search goal, solver, and resource budget.

        Parameters
        ----------
        prover : Prover
            Reasoning context with the current premises.
        goal : z3.ExprRef
            Solver expression for the current obligation.
        budget : int
            Limit on the resources available to proof search.
        """
        self.z = z = prover.z
        self.budget = budget
        self.aliases: dict[str, str] = {}
        self.calls = 0
        self.attempts: list[str] = []
        self.all = list(zip(prover.names.values(), prover.premises, strict=False))
        wanted = symbols(z, goal)
        pending = [(label, e, symbols(z, e)) for label, e in self.all]
        self.relevant = []
        while pending:
            batch = [p for p in pending if p[2] & wanted]
            if not batch:
                break
            pending = [p for p in pending if not p[2] & wanted]
            for label, e, syms in batch:
                self.relevant.append((label, e))
                wanted.update(syms)
        self.relevant.sort(key=lambda p: not p[0].startswith(('lemma ', 'theorem ')))
        self.unknown = False

    def check(
        self: Self,
        items: Sequence[tuple[str, z3.BoolRef]],
        claim: z3.BoolRef,
        role: str,
    ) -> _SearchStep | None:
        """
        Extract a proof core and replay it in a fresh solver.

        Parameters
        ----------
        items : sequence
            Assumptions available for this proof step.
        claim : z3.ExprRef
            Solver expression for the current obligation.
        role : str
            Purpose of the obligation in the candidate proof.

        Returns
        -------
        dict or None
            Checked proof step, or None without a valid core.
        """
        z = self.z

        def solver() -> z3.Solver:
            """
            Allocate a solver within the remaining search budget.

            Returns
            -------
            z3.Solver
                Solver charged against the active budget.

            Raises
            ------
            Limit
                If the search budget has been exhausted.
            """
            if self.calls >= self.budget:
                raise Limit
            self.calls += 1
            s = z.Solver()
            s.set(timeout=1500)
            return s

        s = solver()
        tags = []
        for _, expr in items:
            tag = z.FreshBool('premise')
            tags.append(tag)
            s.assert_and_track(expr, tag)
        s.add(z.Not(claim))
        status = s.check()
        if status != z.unsat:
            if status == z.unknown:
                self.unknown = True
            return None
        core = {t.get_id() for t in s.unsat_core()}
        used = [
            item for tag, item in zip(tags, items, strict=False) if tag.get_id() in core
        ]
        replay = solver()
        replay.add(*(e for _, e in used), z.Not(claim))
        if replay.check() != z.unsat:
            self.unknown = True
            return None
        return _SearchStep(
            role=role,
            claim=str(claim),
            using=[label for label, _ in used],
        )

    def chain(
        self: Self,
        assumptions: list[z3.BoolRef],
        target: z3.BoolRef,
    ) -> list[_SearchStep] | None:
        """
        Find a chain of rule applications from assumptions to target.

        Parameters
        ----------
        assumptions : sequence
            Local premises for the current obligation.
        target : z3.ExprRef
            Solver expression being examined.

        Returns
        -------
        list or None
            Derivation steps, or None if no chain was found.
        """
        z = self.z
        facts = [
            (f'assumption {i + 1}', a) for i, a in enumerate(assumptions)
        ] + self.relevant
        known = {e: (label, e) for label, e in reversed(facts) if z.is_app(e)}
        steps: list[_SearchStep] = []
        fuel = 128

        def derive(
            atom: z3.BoolRef,
            ancestors: set[z3.BoolRef],
        ) -> tuple[str, z3.BoolRef] | None:
            """
            Derive an atom recursively while guarding against cycles.

            Parameters
            ----------
            atom : z3.ExprRef
                Solver expression being examined.
            ancestors : set
                Goals already on the current search path.

            Returns
            -------
            object
                Evidence for the atom when a derivation exists.
            """
            nonlocal fuel
            if atom in known:
                return known[atom]
            if atom in ancestors or len(ancestors) >= 12 or fuel <= 0:
                return None
            fuel -= 1
            for label, rule in self.relevant:
                needs = instantiate(z, rule, atom)
                if not needs:
                    continue
                inputs = []
                for part in needs:
                    found = derive(part, ancestors | {atom})
                    if found is None:
                        break
                    inputs.append(found)
                else:
                    step = self.check(inputs + [(label, rule)], atom, 'local lemma')
                    if step:
                        key = f'step {len(steps) + 1}'
                        steps.append({'id': key, **step})
                        known[atom] = (key, atom)
                        return known[atom]
            return None

        found = derive(target, set())
        if not found or not steps:
            return None
        # Drop checked subgoals that belonged only to abandoned branches.
        needed = required_steps(
            [found[0]],
            ((step['id'], step['using']) for step in reversed(steps)),
        )
        steps = [step for step in steps if step['id'] in needed]
        steps[-1]['role'] = 'conclusion'
        return steps

    def attempt(
        self: Self,
        method: str,
        obligations: list[tuple[str, list[z3.BoolRef], z3.BoolRef]],
    ) -> list[_SearchStep] | None:
        """
        Verify all obligations for a candidate method.

        Parameters
        ----------
        method : str
            Operation selected by the caller.
        obligations : sequence
            Claims required by the candidate strategy.

        Returns
        -------
        list or None
            Checked steps, or None if any obligation failed.
        """
        self.attempts.append(method)
        steps: list[_SearchStep] = []
        for role, assumptions, claim in obligations:
            local = [(f'assumption {i + 1}', a) for i, a in enumerate(assumptions)]
            step = self.check(local + self.relevant, claim, role)
            if not step:
                return None
            steps.append({'assumptions': list(map(str, assumptions)), **step})
        return steps

    def plan(
        self: Self,
        prover: Prover,
        tree: tuple[Any, ...] | None,
        goal: z3.BoolRef,
    ) -> list[_SearchStep] | None:
        """
        Choose a proof method and check its generated steps.

        Parameters
        ----------
        prover : Prover
            Reasoning context with the current premises.
        tree : object
            Parsed expression to traverse.
        goal : z3.ExprRef
            Solver expression for the current obligation.

        Returns
        -------
        list or None
            Successful plan steps, or None when no method succeeds.
        """
        z = self.z
        if (
            tree
            and tree[0] == 'math'
            and tree[1][0] == '∀'
            and tree[1][2] == ('type', 'Natural')
        ):
            from .logic.strategies import build

            _, base, _, assumptions, _, claim = build(
                prover,
                tree,
                goal,
                dict(method='induction', steps=[]),
            )
            steps = self.attempt(
                'induction',
                [('base', [], base), ('successor', assumptions, claim)],
            )
            if steps:
                return steps
        claim = goal
        if z.is_quantifier(goal) and goal.is_forall():
            args = [
                z.FreshConst(goal.var_sort(i), 'arbitrary')
                for i in range(goal.num_vars())
            ]
            self.aliases = {str(a): str(goal.var_name(i)) for i, a in enumerate(args)}
            claim = z.substitute_vars(goal.body(), *reversed(args))
        assumptions = []
        if z.is_implies(claim):
            assumptions = [a for a in flatten(z, claim.arg(0)) if not z.is_true(a)]
            claim = claim.arg(1)
        if z.is_and(claim):
            steps = self.attempt(
                'conjunction',
                [('conjunct', assumptions, c) for c in claim.children()],
            )
            if steps:
                return steps
        if z.is_eq(claim) and z.is_bool(claim.arg(0)):
            a, b = claim.children()
            steps = self.attempt(
                'equivalence',
                [('forward', assumptions + [a], b), ('reverse', assumptions + [b], a)],
            )
            if steps:
                return steps
        if z.is_or(claim):
            a = claim.arg(0)
            steps = self.attempt(
                'cases',
                [
                    ('first case', assumptions + [a], claim),
                    ('remaining case', assumptions + [z.Not(a)], claim),
                ],
            )
            if steps:
                return steps
        if z.is_not(claim):
            if len(assumptions) == 1:
                steps = self.attempt(
                    'contraposition',
                    [('contrapositive', [z.Not(claim)], z.Not(assumptions[0]))],
                )
            else:
                steps = self.attempt(
                    'contradiction',
                    [('contradiction', assumptions + [z.Not(claim)], z.BoolVal(False))],
                )
            if steps:
                return steps
        if z.is_app(claim) and claim.decl().kind() == z.Z3_OP_UNINTERPRETED:
            self.attempts.append('backward chaining')
            steps = self.chain(assumptions, claim)
            if steps:
                for step in steps:
                    step['assumptions'] = list(map(str, assumptions))
                return steps
        return self.attempt('direct', [('conclusion', [], goal)])


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def solve(
    prover: Prover,
    kind: str,
    label: str,
    goal: z3.BoolRef,
    budget: int = 64,
) -> dict[str, Any]:
    """
    Search for a proof within budget and record the outcome.

    Parameters
    ----------
    prover : Prover
        Reasoning context with the current premises.
    kind : str
        Category of declaration or operation.
    label : str
        Name used to identify the statement in reports.
    goal : z3.ExprRef
        Solver expression for the current obligation.
    budget : int, optional
        Limit on the resources available to proof search.

    Returns
    -------
    dict
        Search status and replayed evidence.

    Raises
    ------
    ValueError
        If the budget is outside the supported range.
    """
    if not 1 <= budget <= 512:
        raise ValueError('budget must be from 1 through 512')
    search = Search(prover, goal, budget)
    z = prover.z
    steps = []
    status = 'UNKNOWN'
    reason = ''
    try:
        steps = search.plan(prover, prover.trees.get(label), goal) or []
        if not steps and len(search.relevant) < len(search.all):
            search.attempts.append('full premises')
            step = search.check(search.all, goal, 'conclusion')
            if step:
                steps = [step]
        if steps:
            status = 'PROVED'
        else:
            search.attempts.append('refutation')
            step = search.check(search.all, z.Not(goal), 'refutation')
            if step:
                steps = [step]
                status = 'REFUTED'
            else:
                reason = (
                    'inconclusive solver check'
                    if search.unknown
                    else 'neither side entailed'
                )
    except Limit:
        reason = 'solver budget exhausted'

    def describe(
        text: str,
    ) -> str:
        """
        Normalize whitespace in a proof description.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        str
            Single-line description.
        """
        for key in sorted(search.aliases, key=len, reverse=True):
            text = text.replace(key, search.aliases[key])
        return ' '.join(text.split())

    for step in steps:
        step['claim'] = describe(step['claim'])
        step['assumptions'] = [describe(a) for a in step.get('assumptions', [])]
    used = {name for step in steps for name in step['using']}
    return dict(
        kind=kind,
        name=label,
        status=status,
        method=search.attempts[-1] if steps else 'unresolved',
        attempts=search.attempts,
        reason=reason,
        checks=search.calls,
        available=len(search.all),
        selected=[name for name, _ in search.all if name in used],
        steps=steps,
    )


def display(
    row: dict[str, Any],
) -> None:
    """
    Print the search status and supporting steps.

    Parameters
    ----------
    row : dict
        Outcome and steps for one search goal.
    """
    print(f'{row['status']} {row['kind']} {row['name']}')
    print(
        f'  Search — {row['method']}, {row['checks']} solver checks, {len(row['selected'])} of {row['available']} premises used',
    )
    if row['reason']:
        print('  ' + row['reason'])

    def readable(
        text: str,
    ) -> str:
        """
        Rewrite solver syntax for readable proof output.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        str
            Readable form of the solver expression.
        """
        for prefix in ('class:', 'predicate:', 'individual:'):
            text = text.replace(prefix, '')
        return text

    previous: list[str] = []
    for step in row['steps']:
        if step.get('assumptions') and step['assumptions'] != previous:
            print('  Assume ' + readable(', '.join(step['assumptions'])))
        previous = step.get('assumptions', [])
        print(
            '  '
            + (step['id'] + ' ' if 'id' in step else '')
            + step['role']
            + ' — '
            + readable(step['claim']),
        )
        print('    Using ' + (', '.join(step['using']) or 'logic and arithmetic'))


def run_search(
    program: Program,
    goal: str | None = None,
    budget: int = 64,
) -> list[dict[str, Any]]:
    """
    Run proof search for the requested program goals.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    goal : str, optional
        Name of the requested proof obligation.
    budget : int, optional
        Limit on the resources available to proof search.

    Returns
    -------
    list
        Reports for the selected obligations.

    Raises
    ------
    ValueError
        If the program or goal cannot be searched.
    """
    from .logic.prover import Prover

    _, facts, rules, commands = program
    if 'formulas' not in getattr(facts, 'schema', {}):
        raise ValueError(
            'search requires a linked first-order ontology',
        )
    prover = Prover(facts, rules)
    prover.consistent()
    goals = list(prover.goals)
    for cmd in commands:
        if cmd[0] == 'theorem':
            rule = cmd[1]
            goals.append(('theorem', rule.name, prover.rule(rule)))
        elif cmd[0] == 'prove':
            goal_atom = cmd[1]
            goals.append(('goal', render(goal_atom), prover.atom(goal_atom, {})))
    if not goals:
        raise ValueError(
            'no first-order proof goals; use model prove for specialized obligations',
        )
    target = None
    if goal is not None:
        hits = [
            i
            for i, (_, label, _) in enumerate(goals)
            if label == goal or label.endswith('.' + goal)
        ]
        if len(hits) != 1:
            raise ValueError('expected one goal matching ' + goal)
        target = hits[0]
        goals = goals[: target + 1]
        vocabulary = symbols(prover.z, goals[-1][2])
    reports = []
    for i, (kind, name, expr) in enumerate(goals):
        if (
            target is not None
            and i < target
            and not (symbols(prover.z, expr) & vocabulary)
        ):
            continue
        row = solve(prover, kind, name, expr, budget)
        reports.append(row)
        if row['status'] == 'PROVED' and kind in ('lemma', 'theorem'):
            prover.add(kind + ' ' + name, expr)
    if target is not None:
        result = reports[-1]
        used = set(result['selected'])
        prior = []
        for r in reversed(reports[:-1]):
            if r['kind'] + ' ' + r['name'] in used:
                prior.append(r)
                used.update(r['selected'])
        result['prerequisites'] = prior[::-1]
        return [result]
    return reports


def search_proofs(
    source: str,
    path: Path | None = None,
    *,
    goal: str | None = None,
    budget: int = 64,
) -> list[dict[str, object]]:
    """
    Search for proofs in a private, checked context.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.
    goal : str, optional
        Unique goal label or suffix. Omit to attempt all goals.
    budget : int, optional
        Search budget supplied to the solver for each goal.

    Returns
    -------
    list[dict[str, object]]
        Reports for selected goals with their proof evidence.

    Raises
    ------
    ValueError
        If goals are missing, ambiguous, or unsupported.
    """
    from .validation import checked

    return run_search(checked(source, path), goal, budget)


def command(
    argv: list[str],
) -> int:
    """
    Run the search command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model search',
        description=(
            'Bounded automatic proof search. Generated steps never modify the ontology.'
        ),
    )
    parser.add_argument('file', type=Path)
    parser.add_argument('--goal', help='named goal, optionally namespace-qualified')
    parser.add_argument(
        '--budget',
        type=int,
        default=64,
        help='solver calls per goal including replay (1-512)',
    )
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    try:
        rows = search_proofs(
            args.file.read_text(encoding='utf8'),
            args.file,
            goal=args.goal,
            budget=args.budget,
        )
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            for row in rows:
                prerequisites = row.get('prerequisites', [])
                assert isinstance(prerequisites, list)
                for prior in prerequisites:
                    display(prior)
                display(row)
        return 0 if all(r['status'] == 'PROVED' for r in rows) else 1
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


# !SECTION
