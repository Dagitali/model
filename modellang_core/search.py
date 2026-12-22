"""
Bounded automatic proof search. Generated steps never modify the ontology.
"""

import argparse
import json
import sys
from pathlib import Path

from .logic import render


def symbols(
    z,
    expr,
):
    """Nonlogical vocabulary, including individual constants and predicates."""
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
    z,
    expr,
):
    if z.is_and(expr):
        return [a for child in expr.children() for a in flatten(z, child)]
    return [expr]


def instantiate(
    z,
    rule,
    target,
):
    """Match a universally quantified atomic head, binding every variable."""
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
    values = {}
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


class Limit(Exception):
    pass


class Search:
    def __init__(
        self,
        prover,
        goal,
        budget,
    ):
        self.z = z = prover.z
        self.budget = budget
        self.aliases = {}
        self.calls = 0
        self.attempts = []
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
        self,
        items,
        claim,
        role,
    ):
        """Extract an unsat core and replay it in a fresh untracked solver."""
        z = self.z

        def solver():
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
        return dict(role=role, claim=str(claim), using=[label for label, _ in used])

    def chain(
        self,
        assumptions,
        target,
    ):
        z = self.z
        facts = [
            (f'assumption {i + 1}', a) for i, a in enumerate(assumptions)
        ] + self.relevant
        known = {e: (label, e) for label, e in reversed(facts) if z.is_app(e)}
        steps = []
        fuel = 128

        def derive(
            atom,
            ancestors,
        ):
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
                        steps.append(dict(id=key, **step))
                        known[atom] = (key, atom)
                        return known[atom]
            return None

        found = derive(target, set())
        if not found or not steps:
            return None
        # Drop checked subgoals that belonged only to abandoned branches.
        needed = {found[0]}
        for step in reversed(steps):
            if step['id'] in needed:
                needed.update(step['using'])
        steps = [step for step in steps if step['id'] in needed]
        steps[-1]['role'] = 'conclusion'
        return steps

    def attempt(
        self,
        method,
        obligations,
    ):
        self.attempts.append(method)
        steps = []
        for role, assumptions, claim in obligations:
            local = [(f'assumption {i + 1}', a) for i, a in enumerate(assumptions)]
            step = self.check(local + self.relevant, claim, role)
            if not step:
                return None
            steps.append(dict(assumptions=list(map(str, assumptions)), **step))
        return steps

    def plan(
        self,
        prover,
        tree,
        goal,
    ):
        z = self.z
        if (
            tree
            and tree[0] == 'math'
            and tree[1][0] == '∀'
            and tree[1][2] == ('type', 'Natural')
        ):
            from .strategies import build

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


def solve(
    prover,
    kind,
    label,
    goal,
    budget=64,
):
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
        text,
    ):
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
    row,
):
    print(f'{row['status']} {row['kind']} {row['name']}')
    print(
        f'  Search — {row['method']}, {row['checks']} solver checks, {len(row['selected'])} of {row['available']} premises used',
    )
    if row['reason']:
        print('  ' + row['reason'])

    def readable(
        text,
    ):
        for prefix in ('class:', 'predicate:', 'individual:'):
            text = text.replace(prefix, '')
        return text

    previous = []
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
    program,
    goal=None,
    budget=64,
):
    from .prover import Prover

    _, facts, rules, commands = program
    if 'formulas' not in getattr(facts, 'schema', {}):
        raise ValueError(
            'search requires a linked first-order MODEL ontology (0.4 or later)',
        )
    prover = Prover(facts, rules)
    prover.consistent()
    goals = list(prover.goals)
    for kind, item in commands:
        if kind == 'theorem':
            goals.append((kind, item.name, prover.rule(item)))
        elif kind == 'prove':
            goals.append(('goal', render(item), prover.atom(item, {})))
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
        If goals are missing, ambiguous or unsupported.
    """
    from .certificates import checked

    return run_search(checked(source, path), goal, budget)


def command(
    argv,
):
    parser = argparse.ArgumentParser(prog='model search', description=__doc__)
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
                for prior in row.get('prerequisites', []):
                    display(prior)
                display(row)
        return 0 if all(r['status'] == 'PROVED' for r in rows) else 1
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
