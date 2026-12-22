"""Civil-day intervals, temporal proof obligations and dated Horn snapshots."""

import re
from copy import copy
from datetime import date

from .contexts import bullets
from .logic import ID, close, verify
from .modules import validate
from .prover import Prover

END = date.max.toordinal() + 1
RELATIONS = {
    'before',
    'after',
    'during',
    'overlaps',
    'starts',
    'finishes',
    'meets',
    'equals',
}


def day(
    s,
):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', s):
        raise ValueError('expected YYYY-MM-DD')
    return date.fromisoformat(s).toordinal()


def iso(
    i,
):
    return 'present' if i == END else date.fromordinal(i).isoformat()


def interval(
    node,
):
    data = {k: v for k, v, _ in node.mapping()}
    if set(data) == {'at'}:
        start = day(data['at'])
        return start, start + 1
    node.check(set(data) == {'from', 'until'}, 'expected at or from and until')
    a, b = day(data['from']), data['until']
    b = END if b == 'present' else day(b)
    node.check(a < b, 'empty or reversed interval')
    return a, b


def install(
    module,
    blocks,
):
    module.events = {}
    module.periods = {}
    if 'intervals' in blocks:
        for name, _, node in blocks['intervals'].mapping():
            node.check(re.fullmatch(ID, name), 'expected interval name')
            module.periods[name] = interval(node)
    if 'timeline' in blocks:
        for who, _, roles in blocks['timeline'].mapping():
            module.declare(who, 'individual')
            for role, _, node in roles.mapping():
                module.declare(role, 'class')
                module.program[1].declared.add(role)
                label = who + '.' + role
                if len(node.children) == 1 and node.children[0].text == 'undated':
                    module.events[label] = None
                else:
                    module.events[label] = interval(node)
                    module.periods[label] = module.events[label]


def ordering(
    m,
):
    edges = set()
    if 'ordering' in m.graph_blocks:
        for stmt in bullets(m.graph_blocks['ordering']):
            parts = stmt.split()
            if (
                len(parts) != 3
                or parts[1] != 'before'
                or not {parts[0], parts[2]} <= m.events.keys()
            ):
                raise ValueError(
                    'ordering expects two timeline entries separated by before',
                )
            edges.add((parts[0], parts[2]))
    return sorted(edges)


def temporal_theory(
    module,
    edges,
):
    import z3 as z

    solver = z.Solver()
    solver.set(timeout=3000)
    spans = {}
    labels = {}

    def add(
        expression,
        label,
    ):
        key = f'interval_{len(labels)}'
        labels[key] = label
        solver.assert_and_track(expression, key)

    for key, period in (module.events | module.periods).items():
        a, b = z.Ints('start:' + key + ' end:' + key)
        spans[key] = (a, b)
        solver.add(a >= 1, a < b, b <= END)
        if period:
            add(
                z.And(a == period[0], b == period[1]),
                f'{key} [{iso(period[0])}, {iso(period[1])})',
            )
    for x, y in edges:
        add(spans[x][1] < spans[y][0], f'{x} before {y}')

    def support():
        return sorted(labels[str(item)] for item in solver.unsat_core())

    if solver.check() != z.sat:
        raise ValueError(
            'inconsistent or inconclusive temporal order ' + ', '.join(support()),
        )

    def prove(
        x,
        op,
        y,
    ):
        if x not in spans or y not in spans:
            raise ValueError('unknown interval')
        a, b = spans[x]
        u, v = spans[y]
        claim = {
            'before': b < u,
            'after': v < a,
            'meets': b == u,
            'during': z.And(u < a, b < v),
            'overlaps': z.And(a < u, u < b, b < v),
            'starts': z.And(a == u, b < v),
            'finishes': z.And(u < a, b == v),
            'equals': z.And(a == u, b == v),
        }[op]
        for condition, status in ((z.Not(claim), 'PROVED'), (claim, 'REFUTED')):
            solver.push()
            solver.add(condition)
            answer = solver.check()
            reasons = support() if answer == z.unsat else []
            solver.pop()
            if answer == z.unsat:
                return status, reasons
        return 'UNKNOWN', []

    return prove


def link(
    entry,
    modules,
    facts,
    rules,
):
    events = []
    meta = {}
    spatial = []
    for m in modules:
        if m.minor < 19:
            continue
        if 'spatial' in m.graph_blocks:
            spatial.extend(
                m.namespace + '.' + r.name[8:-1]
                for r in m.program[2]
                if r.name.startswith('inverse(')
            )
        edges = ordering(m)
        if edges or 'temporal' in m.graph_blocks:
            m.interval_goal = temporal_theory(m, edges)
        meta[m.namespace] = dict(
            intervals=m.periods,
            events=m.events,
            ordering=edges,
            contexts=m.contexts,
        )
        for key, bounds in m.events.items():
            if bounds:
                who, role = key.split('.')
                events.append(
                    (
                        bounds,
                        ('isa', m.resolve(who, 'individual'), m.resolve(role, 'class')),
                        m.namespace + ' timeline ' + key,
                    ),
                )
    facts.schema['spatial'] = sorted(spatial)
    facts.schema['scope_data'] = meta
    checks = []
    if 'temporal' in entry.graph_blocks:
        for goal in bullets(entry.graph_blocks['temporal']):
            parts = goal.split()
            if len(parts) != 3 or parts[1] not in RELATIONS:
                raise ValueError('invalid temporal goal ' + goal)
            x, op, y = parts
            result, support = entry.interval_goal(x, op, y)
            checks.append((result, goal, support))
    facts.temporal_results = checks
    facts.schema['temporal_goals'] = [goal for _, goal, _ in checks]
    if not events:
        return
    cuts = sorted({1, END} | {i for bounds, _, _ in events for i in bounds})
    slices = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        local = copy(facts)
        for (start, end), atom, label in events:
            if start <= a < end:
                local.setdefault(atom, label)
        proof, _ = close(local, rules)
        verify(proof, local, rules)
        try:
            validate(local, proof)
            Prover(local, rules).consistent()
        except ValueError as exc:
            raise ValueError(f'valid [{iso(a)}, {iso(b)}): {exc}') from None
        slices.append(
            dict(
                start=a,
                end=b,
                proof=[
                    [*atom, label, parents] for atom, (label, parents) in proof.items()
                ],
            ),
        )
    facts.schema['slices'] = slices
