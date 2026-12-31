"""
:mod:`modellang_core.logic.frames` module.

Build finite Kripke frames and validate accessibility and agent relations.
Keep source rows for formula checks after the frame is complete.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from ..kernel import require
from ..language.source import Node, bullets, fields
from ..lexical import ID
from ..parsing import MODAL_ALIASES, MODAL_PREFIX
from ..temporal import day

if TYPE_CHECKING:
    from ..language.resolution import Module
    from ..language.syntax import Facts

# SECTION: CONSTANTS


SECTIONS = {'worlds', 'accessibility', 'agents', 'modal', 'laws', 'counterfactuals'}

# !SECTION


# SECTION: TYPE ALIASES


type FormulaLocation = tuple[Node, str, bool]


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _formulas(
    node: Node,
    locations: list[FormulaLocation],
    *,
    inline: str = '',
    complete: bool = False,
) -> list[str]:
    """
    Collect formulas with their source rows and valuation restrictions.

    Parameters
    ----------
    node : Node
        Declaration containing a list of formulas.
    locations : list
        Source rows to check once all agents have been collected.
    inline : str, optional
        Bracketed names in a world's facts field.
    complete : bool, optional
        Restrict world premises to signed atoms and memberships.

    Returns
    -------
    list of str
        Original expressions for the frame and its evidence.
    """
    if inline:
        with node.locate_errors():
            texts = array(inline)
        rows = [node] * len(texts)
    else:
        texts = list(bullets(node))
        rows = node.children
    for row, text in zip(rows, texts, strict=True):
        locations.append((row, text, complete))
    return texts


# !SECTION


# SECTION: FUNCTIONS


def agent_relation(
    frame: dict[str, Any],
    agent: str,
    operator: str,
) -> dict[str, list[str]]:
    """
    Select an agent's accessibility relation for a modal operator.

    Parameters
    ----------
    frame : dict
        Frame containing the declared agents.
    agent : str
        Agent named by the formula.
    operator : str
        Parsed knowledge or belief operator.

    Returns
    -------
    dict
        Accessible worlds indexed by the starting world.

    Raises
    ------
    ValueError
        If the agent or its requested relation is missing.
    """
    kind = 'knowledge' if operator == 'knows' else 'belief'
    agents: dict[str, dict[str, dict[str, list[str]]]] = frame.get('agents', {})
    require(agent in agents, 'unknown agent ' + agent)
    require(kind in agents[agent], f'{agent} has no {kind} relation')
    return agents[agent][kind]


def agent_snapshot(
    frame: dict[str, Any],
) -> dict[str, dict[str, dict[str, list[str]]]]:
    """
    Copy the agent relations for inspection or countermodel output.

    Parameters
    ----------
    frame : dict
        Compiled frame, which may share a knowledge cell or uniform belief
        list across several worlds.

    Returns
    -------
    dict
        Agent relations with an independent successor list for each world.
    """
    return {
        name: {
            kind: {world: list(targets) for world, targets in edges.items()}
            for kind, edges in relations.items()
        }
        for name, relations in frame.get('agents', {}).items()
    }


def array(
    value: str,
) -> list[str]:
    """
    Read a list of distinct names.

    Parameters
    ----------
    value : str
        Bracketed list of identifiers.

    Returns
    -------
    list
        Validated names in input order.
    """
    require(value.startswith('[') and value.endswith(']'), 'expected a bracketed list')
    names = fields(value[1:-1]) if value[1:-1].strip() else []
    require(
        len(set(names)) == len(names) and all(re.fullmatch(ID, x) for x in names),
        'expected distinct identifiers',
    )
    return names


def collect(
    module: Module,
    facts: Facts,
) -> tuple[dict[str, Any], list[FormulaLocation]]:
    """
    Compile world facts, accessibility, and modal laws.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    facts : dict
        Ground assertions and associated schema metadata.

    Returns
    -------
    tuple
        Validated frame and source rows for subsequent formula checks.
    """
    blocks = module.graph_blocks
    if 'worlds' not in blocks:
        first = next(node for key, node in blocks.items() if key in SECTIONS)
        first.fail('modal sections require worlds')
    options = {}
    option_nodes = {}
    domain = []
    if 'modal' in blocks:
        for key, value, row in blocks['modal'].mapping():
            row.check(
                key in {'actual', 'system', 'valuation', 'domain'},
                'unknown modal option',
            )
            if key == 'domain':
                with row.locate_errors():
                    domain = array(value)
            elif key == 'valuation':
                row.check(
                    value in ('open', 'complete'),
                    'expected open or complete valuation',
                )
            options[key] = value
            option_nodes[key] = row
    locations: list[FormulaLocation] = []
    worlds = {}
    rows = {}
    allowed = {'facts', 'context', 'at'}
    if module.minor >= 21:
        allowed.add('weight')
    for name, _, node in blocks['worlds'].mapping():
        node.check(
            re.fullmatch(ID, name) and name not in module.contexts,
            'invalid or ambiguous world ' + name,
        )
        rows[name] = node
        data = {k: (v, n) for k, v, n in node.mapping()}
        for key, (_, row) in data.items():
            row.check(key in allowed, 'unknown world field')
        premises: list[list[str]] = []
        if 'facts' in data:
            value, row = data['facts']
            items = _formulas(
                row,
                locations,
                inline=value,
                complete=options.get('valuation') == 'complete',
            )
            premises.extend([name + ' fact', item] for item in items)
        if 'context' in data:
            ctx, row = data['context']
            row.check(ctx in module.contexts, 'unknown context ' + ctx)
            while ctx:
                group = module.contexts[ctx]
                premises.extend([ctx + ' assumption', s] for s in group['assumes'])
                ctx = group['parent']
        if 'at' in data:
            when, row = data['at']
            with row.locate_errors():
                t = day(when)
            slices = [
                x for x in facts.schema.get('slices', []) if x['start'] <= t < x['end']
            ]
            row.check(slices, 'at requires a dated timeline')
            for p, x, y, label, _ in slices[0]['proof']:
                if p == 'isa' and all(
                    v.startswith(module.namespace + '.') for v in (x, y)
                ):
                    premises.append(
                        [when + ' ' + label, f'{y.split('.')[1]}({x.split('.')[1]})'],
                    )
        worlds[name] = premises
    actual = options.get(
        'actual',
        'Actual' if 'Actual' in worlds else next(iter(worlds)),
    )
    if 'actual' in option_nodes:
        option_nodes['actual'].check(actual in worlds, 'unknown actual world ' + actual)
    edges: dict[str, list[str]] = {w: [] for w in worlds}
    if 'accessibility' in blocks:
        for w, value, node in blocks['accessibility'].mapping():
            node.check(w in worlds, 'unknown world ' + w)
            rows[w] = node
            with node.locate_errors():
                edges[w] = array(value)
    frame: dict[str, Any] = dict(
        actual=actual,
        worlds=worlds,
        edges=edges,
        system=options.get('system', 'K'),
        valuation=options.get('valuation', 'open'),
        domain=domain,
        goals=[],
        laws=[],
        scenarios={},
    )
    validate_frame(frame, system_node=option_nodes.get('system'), rows=rows)
    if 'agents' in blocks:
        blocks['agents'].check(
            module.minor >= 27,
            'agents require a typed ontology with worlds',
        )
        frame['agents'] = collect_agents(blocks['agents'], worlds)
    if 'prove' in blocks:
        for w, _, node in blocks['prove'].mapping():
            if w in module.contexts:
                continue
            node.check(w in worlds and node.children, 'unknown proof world ' + w)
            frame['goals'].extend([w, s] for s in _formulas(node, locations))
    if 'laws' in blocks:
        frame['laws'] = _formulas(blocks['laws'], locations)
    if 'counterfactuals' in blocks:
        for label, _, node in blocks['counterfactuals'].mapping():
            node.check(re.fullmatch(ID, label), 'invalid scenario name')
            d = {k: (v, n) for k, v, n in node.mapping()}
            node.check(
                {'assuming', 'infer'}
                <= d.keys()
                <= {'assuming', 'infer', 'from', 'select', 'rules'},
                'expected assuming and infer',
            )
            base = d['from'][0] if 'from' in d else actual
            if 'from' in d:
                d['from'][1].check(base in worlds, 'unknown scenario origin')
            policy = d['select'][0] if 'select' in d else None
            selection = d['select'][1] if 'select' in d else node
            selection.check(
                policy == 'accessible' or (policy is None and 'rules' in d),
                'declare select: accessible or local rules',
            )
            scenario: dict[str, str | list[str] | None] = dict(
                origin=base,
                select=policy,
            )
            for k in ('assuming', 'infer', 'rules'):
                if k in d:
                    row = d[k][1]
                    row.check(row.children, 'expected nonempty ' + k)
                    scenario[k] = _formulas(row, locations)
                else:
                    scenario[k] = []
            frame['scenarios'][label] = scenario
    return frame, locations


def collect_agents(
    block: Node,
    worlds: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """
    Validate knowledge partitions and belief relations by agent.

    Parameters
    ----------
    block : Node
        Root of the indented declarations to read.
    worlds : dict
        Worlds declared in the frame.

    Returns
    -------
    dict
        Relations indexed by agent and modality.
    """
    agents = {}
    for name, _, node in block.mapping():
        node.check(
            re.fullmatch(ID, name)
            and name not in MODAL_ALIASES
            and name not in MODAL_PREFIX,
            'invalid or reserved agent ' + name,
        )
        relations = {}
        for kind, value, section in node.mapping():
            section.check(
                kind in ('knowledge', 'belief'),
                'expected knowledge or belief',
            )
            edges = {}
            origins: dict[str, Node] = {}
            if kind == 'knowledge':
                section.check(not value, 'expected a list of knowledge cells')
                for row, text in zip(section.children, bullets(section), strict=True):
                    with row.locate_errors():
                        cell = array(text)
                    row.check(cell, 'empty knowledge cell for ' + name)
                    for w in cell:
                        row.check(w in worlds, 'unknown knowledge world ' + w)
                        row.check(
                            w not in edges,
                            'overlapping knowledge cells at ' + w,
                        )
                        edges[w] = cell
            else:
                if value:
                    with section.locate_errors():
                        targets = array(value)
                    edges = dict.fromkeys(worlds, targets)
                else:
                    for w, text, row in section.mapping():
                        row.check(w in worlds, 'unknown belief world ' + w)
                        origins[w] = row
                        with row.locate_errors():
                            edges[w] = array(text)
                for w, targets in edges.items():
                    row = origins.get(w, section)
                    row.check(targets, f'{name} needs a nonempty belief set at {w}')
                    for v in targets:
                        row.check(v in worlds, 'unknown belief target ' + v)
            missing = worlds.keys() - edges.keys()
            section.check(
                not missing,
                f'{name} missing {kind} worlds: ' + ', '.join(sorted(missing)),
            )
            if origins:
                # A uniform belief list already satisfies KD45.
                # Serial + transitive + Euclidean iff each successor shares
                # its origin's nonempty successor set.
                sets = {w: frozenset(targets) for w, targets in edges.items()}
                for w, targets in edges.items():
                    for v in targets:
                        origins[w].check(
                            sets[w] == sets[v],
                            'KD45 requires identical belief sets '
                            f'for {name} at {w} and accessible {v}',
                        )
            relations[kind] = edges
        agents[name] = relations
    return agents


def validate_frame(
    frame: dict[str, Any],
    *,
    system_node: Node | None = None,
    rows: dict[str, Node] | None = None,
) -> None:
    """
    Check the declared worlds and accessibility relation.

    Parameters
    ----------
    frame : dict
        Worlds, accessibility relations, and local assertions.
    system_node : Node, optional
        Declaration of the modal system.
    rows : dict, optional
        Accessibility rows or world declarations for omitted rows.
    """
    edges = frame['edges']
    system = frame['system']
    check = system_node.check if system_node else require
    check(
        system in ('K', 'D', 'T', 'B', 'S4', 'S5'),
        'unknown modal system ' + system,
    )
    checks = {name: node.check for name, node in (rows or {}).items()}
    for w, targets in edges.items():
        check = checks.get(w, require)
        if system == 'D':
            check(targets, f'D requires seriality at {w}')
        if system in ('T', 'B', 'S4', 'S5'):
            check(w in targets, f'{system} requires reflexivity at {w}')
        for v in targets:
            check(v in edges, 'unknown accessible world ' + v)

    # Check all targets before following an edge to test frame properties.
    for w, targets in edges.items():
        for v in targets:
            if system in ('B', 'S5'):
                check = checks.get(v, require)
                check(w in edges[v], f'{system} requires symmetry: missing {v} → {w}')
            if system in ('S4', 'S5'):
                check = checks.get(w, require)
                for u in edges[v]:
                    check(
                        u in targets,
                        f'{system} requires transitivity: missing {w} → {u}',
                    )


# !SECTION
