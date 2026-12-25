"""
:mod:`modellang_core.temporal` module.

Civil-day intervals, temporal proof obligations and dated Horn snapshots.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from copy import copy
from datetime import date
from itertools import pairwise
from typing import TYPE_CHECKING

from .contexts import bullets
from .logic import ID, Rule, close, verify
from .modules import validate
from .prover import Prover
from .syntax import Facts, Node

if TYPE_CHECKING:
    import z3

    from .modules import Module

# SECTION: CONSTANTS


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


# !SECTION


# SECTION: FUNCTIONS


def day(
    s: str,
) -> int:
    """
    Convert an ISO calendar date to an ordinal.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    int
        Ordinal day in the proleptic Gregorian calendar.

    Raises
    ------
    ValueError
        If the value is not a valid ISO calendar date.
    """
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', s):
        raise ValueError('expected YYYY-MM-DD')
    return date.fromisoformat(s).toordinal()


def iso(
    i: int,
) -> str:
    """
    Format an ordinal or the open-ended present boundary.

    Parameters
    ----------
    i : int
        Calendar ordinal or the open-ended sentinel.

    Returns
    -------
    str
        ISO date or the present marker.
    """
    return 'present' if i == END else date.fromordinal(i).isoformat()


def interval(
    node: Node,
) -> tuple[int, int]:
    """
    Read a date or half-open interval as ordinal bounds.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    tuple
        Inclusive start and exclusive end.
    """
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
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register timelines, interval constraints and dated statements.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.
    """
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
    m: Module,
) -> list[tuple[str, str]]:
    """
    Validate and order the temporal relationships.

    Parameters
    ----------
    m : Module
        Module with timeline declarations.

    Returns
    -------
    list
        Validated ordering edges in stable order.

    Raises
    ------
    ValueError
        If the ordering declaration is malformed.
    """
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
    module: Module,
    edges: list[tuple[str, str]],
) -> Callable[[str, str, str], tuple[str, list[str]]]:
    """
    Prepare a prover for the module's temporal relationships.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    edges : object
        Relationships in the dependency or ordering graph.

    Returns
    -------
    callable
        Function that checks a proposed interval relation.

    Raises
    ------
    ValueError
        If the ordering is inconsistent or cannot be established.
    """
    import z3 as z

    solver = z.Solver()
    solver.set(timeout=3000)
    spans = {}
    labels = {}

    def add(
        expression: z3.BoolRef,
        label: str,
    ) -> None:
        """
        Assert a temporal constraint with a supporting label.

        Parameters
        ----------
        expression : str
            Expression in MODEL syntax.
        label : str
            Name used to identify the statement in reports.
        """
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

    def support() -> list[str]:
        """
        Collect the labels supporting the current temporal result.

        Returns
        -------
        list
            Source labels in the unsatisfiable core.
        """
        return sorted(labels[str(item)] for item in solver.unsat_core())

    if solver.check() != z.sat:
        raise ValueError(
            'inconsistent or inconclusive temporal order ' + ', '.join(support()),
        )

    def prove(
        x: str,
        op: str,
        y: str,
    ) -> tuple[str, list[str]]:
        """
        Check an ordering claim and report its verdict and support.

        Parameters
        ----------
        x : str
            Identifier of the first interval.
        op : str
            Operation or operator to apply.
        y : str
            Identifier of the second interval.

        Returns
        -------
        tuple
            Verdict and available supporting labels.

        Raises
        ------
        ValueError
            If an interval is unknown.
        """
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
    entry: Module,
    modules: list[Module],
    facts: Facts,
    rules: list[Rule],
) -> None:
    """
    Link dated facts and compute the affected snapshots.

    Parameters
    ----------
    entry : Module
        Root module of the linked program.
    modules : sequence
        Modules reachable from the entry point.
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.

    Raises
    ------
    ValueError
        If a temporal goal or interval is invalid.
    """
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
    for a, b in pairwise(cuts):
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


# !SECTION
