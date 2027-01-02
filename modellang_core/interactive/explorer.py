"""
:mod:`modellang_core.interactive.explorer` module.

Offline directed graph projections of MODEL's checked reasoning.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Hashable
from importlib.resources import files
from pathlib import Path
from typing import Any, Self

from ..analogy.mapping import symbols
from ..analogy.theory import formula, local
from ..kernel import dictionary_refs
from ..language.loading import read_buffer
from ..language.provenance import manifest
from ..language.source import tree
from ..language.validation import checked, prepare
from ..logic.horn import Atom, Program, close
from ..logic.proofs.search import run_search
from ..presentation.rendering import render
from .comparison import compare_versions

# SECTION: CLASSES


class Graph:
    """Collect labeled nodes and directed edges for an explorer view."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        title: str,
    ) -> None:
        """
        Initialize a titled graph with empty node and edge indexes.

        Parameters
        ----------
        title : str
            Heading to display.
        """
        self.title = title
        self.nodes: dict[tuple[Hashable, ...], dict[str, Any]] = {}
        self.steps: dict[tuple[str, str], tuple[list[str], list[dict[str, Any]]]] = {}
        self.edges: dict[tuple[int, int, str], dict[str, int | str]] = {}

    # !SECTION

    # SECTION: Instance Methods

    def data(self: Self) -> dict[str, Any]:
        """
        Export the nodes and edges for rendering.

        Returns
        -------
        dict
            Graph title, nodes, and edges.
        """
        return dict(
            title=self.title,
            nodes=list(self.nodes.values()),
            edges=list(self.edges.values()),
        )

    def edge(
        self: Self,
        a: int,
        b: int,
        label: str,
    ) -> None:
        """
        Connect two nodes with a labeled edge.

        Parameters
        ----------
        a : int
            Source node index.
        b : int
            Destination node index.
        label : str
            Name used to identify the statement in reports.
        """
        self.edges[a, b, label] = dict(source=a, target=b, label=label)

    def node(
        self: Self,
        key: tuple[Hashable, ...],
        label: str,
        kind: str,
        detail: str = '',
        status: str = '',
        scope: str = '',
    ) -> int:
        """
        Register a node and obtain its stable identifier.

        Parameters
        ----------
        key : tuple
            Lookup key in the current scope.
        label : str
            Name used to identify the statement in reports.
        kind : str
            Category of declaration or operation.
        detail : str, optional
            Additional text for the selected node.
        status : str, optional
            Outcome to display.
        scope : str, optional
            Namespace or context that limits the operation.

        Returns
        -------
        int
            Identifier shared by references to this node.
        """
        if key not in self.nodes:
            self.nodes[key] = dict(
                id=len(self.nodes),
                label=label,
                kind=kind,
                detail=detail,
                status=status,
                scope=scope,
            )
        return int(self.nodes[key]['id'])

    # !SECTION


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _comparison(
    report: dict[str, Any],
) -> Graph:
    """
    Connect changed claims to their earlier evidence and updated sources.

    Parameters
    ----------
    report : dict
        Independent verdicts and diagnostics for two ontology versions.

    Returns
    -------
    Graph
        Changes, premise gaps, and findings grouped by version.
    """
    graph = Graph('Comparison')
    changes = report['changes']
    losses = sum(row['lostSupport'] for row in changes)
    summary = graph.node(
        ('summary',),
        f'{losses} lost support',
        'Summary',
        f'{len(changes)} claim changes\n{len(report['modules'])} changed sources\n'
        'Choose a claim to compare evidence. Follow incoming links to its premises.',
        scope='Comparison',
    )
    for name, pins in report['modules'].items():
        lines = []
        for side, pin in pins.items():
            lines.append(side.title())
            if pin:
                lines.extend(f'{key}: {value}' for key, value in pin.items())
            else:
                lines.append('Absent')
        graph.node(('module', name), name, 'Source', '\n'.join(lines), scope='Sources')
    for i, row in enumerate(changes + report['unresolved']):
        label = row['claim']
        if 'before' in row:
            status = 'LOST SUPPORT' if row['lostSupport'] else 'CHANGED'
            if 'INCONCLUSIVE' in (row['before'], row['after']):
                status = 'INCONCLUSIVE'
            lines = [f'{row['before']} → {row['after']}', *row['diagnostics']]
            if row['revised']:
                lines.append('The statement itself changed.')
            for field, title in [
                ('previousEvidence', 'Before'),
                ('currentEvidence', 'After'),
            ]:
                if row[field]:
                    lines.extend([title, *row[field]])
        else:
            status, lines = 'UNKNOWN', ['Open goal in both versions']
        goal = graph.node(
            ('change', i),
            label,
            'Claim',
            '\n'.join(lines),
            status,
            'Claims',
        )
        graph.edge(goal, summary, status.lower())
        for premise in row.get('previousEvidence', []):
            removed = premise in row['missingPremises']
            parent = graph.node(
                ('support', premise),
                premise,
                'Premise',
                premise,
                'REMOVED OR MODIFIED' if removed else '',
                'Before',
            )
            graph.edge(parent, goal, 'missing' if removed else 'previously used')
            owner = (
                premise.partition(' fact line ')[0]
                if ' fact line ' in premise
                else premise.partition(' ')[2].partition('.')[0]
            )
            if source := graph.nodes.get(('module', owner)):
                graph.edge(source['id'], parent, 'declares')
        for candidate in row['candidates']:
            need = candidate['premise']
            parent = graph.node(
                ('need', need),
                need,
                'Missing premise',
                need,
                'UNKNOWN',
                'After',
            )
            graph.edge(parent, goal, candidate['rule'])
    for field, title in [
        ('redundantRules', 'Redundant rule'),
        ('emptyClasses', 'Empty class'),
        ('inconclusive', 'Inconclusive'),
    ]:
        first, second = set(report['before'][field]), set(report['after'][field])
        for item in sorted(first | second):
            side = (
                'Both'
                if item in first & second
                else 'Before'
                if item in first
                else 'After'
            )
            graph.node((field, item), item.partition(': ')[0], title, item, scope=side)
    return graph


def _dependencies(
    graph: Graph,
    scope: str,
    program: Program,
    views: list[Graph],
) -> None:
    """
    Link evidence to the exact module snapshots used for this projection.

    Parameters
    ----------
    graph : Graph
        Dependency view shared by all scopes.
    scope : str
        Namespace or side of an analogy.
    program : Program
        Validated input with its already resolved imports.
    views : list
        Ontology, inference, and proof views to annotate.
    """
    _, facts, rules, _ = program
    if not hasattr(facts, 'module') and not hasattr(facts, 'original'):
        return
    lock = manifest(program, include_packages=True)
    modules = lock['modules']
    entry = lock['entry']
    ontology, inference, proofs = views
    if len(modules) == 1 and not (inference.nodes or proofs.nodes):
        return
    ids = {}
    dictionaries = set()
    for name, record in modules.items():
        package = record.get('package', {})
        kind = 'Module'
        version = package.get('version')
        if package.get('kind') == 'dictionary':
            kind = 'Dictionary'
            dictionaries.add(name)
        # Keep local paths and remote URLs out of exported snapshots.
        metadata = {
            k: package[k]
            for k in (
                'name',
                'publisher',
                'version',
                'sha256',
                'commit',
                'license',
                'attribution',
            )
            if package.get(k)
        }
        details = [
            name,
            f'Format version: {record['version']}',
            f'Source SHA-256: {record['sha256']}',
        ]
        for field, value in metadata.items():
            caption = 'Package SHA-256' if field == 'sha256' else field.title()
            details.append(f'{caption}: {value}')
        index = graph.node(
            (scope, name),
            f'{name} {version}' if version else name,
            kind,
            '\n'.join(details),
            scope=scope,
        )
        ids[name] = index
        node = graph.nodes[scope, name]
        node['namespace'] = name
        node['sha256'] = record['sha256']
        node['formatVersion'] = record['version']
        if package:
            node['package'] = metadata
    for name, record in modules.items():
        for alias, imported in record['imports'].items():
            graph.edge(ids[imported], ids[name], f'import as {alias}')

    locations = dict(getattr(facts, 'premise_lines', {}))
    for key, location in getattr(facts, 'premise_locations', {}).items():
        if (line := location.rpartition(':')[2]).isdigit():
            locations[key] = int(line)
    origins = {}
    for atom, label in facts.items():
        origins[label + ' ' + render(atom)] = (label, [list(atom)])
    premise_terms = {
        rule.name: [list(atom) for atom in (*rule.body, rule.head)] for rule in rules
    }
    if dictionaries:
        for _, name, term in getattr(facts, 'schema', {}).get('formulas', ()):
            premise_terms[name] = [list(symbols(term))]
    for (side, key), node in ontology.nodes.items():
        if not isinstance(key, str):
            continue
        if side == scope and (owner := key.partition('.')[0]) in ids:
            node['sources'] = [ids[owner]]
    for view in (inference, proofs):
        for (side, key), node in view.nodes.items():
            if side != scope:
                continue
            if view is inference:
                label = node['origin']
                assert isinstance(key, tuple)
                atoms = [list(key)]
            elif key in origins:
                label, atoms = origins[key]
            else:
                assert isinstance(key, str)
                label = key.partition(' ')[2]
                atoms = []
            owner = label.partition('.')[0]
            if match := re.fullmatch(r'(?:(\S+) )?fact line (\d+)', label):
                owner = match[1] or entry
                node['line'] = int(match[2])
            elif label in locations:
                node['line'] = locations[label]
            if owner not in ids:
                owner = entry
            references = dictionary_refs(
                [*atoms, *premise_terms.get(label, ())],
                dictionaries,
            )
            node['sources'] = [ids[owner], *(ids[n] for n in references if n != owner)]


def _proof_trees(
    proofs: Graph,
) -> Graph:
    """
    Expand proved obligations without treating solver failures as evidence.

    Parameters
    ----------
    proofs : Graph
        Summary view with search steps and selected supports.

    Returns
    -------
    Graph
        Shared premises, step-local assumptions, and proved conclusions.
    """
    tree_view = Graph('Proof trees')
    for key, node in proofs.nodes.items():
        if node['status'] not in ('', 'PROVED') or node['kind'] == 'Transfer':
            continue
        index = len(tree_view.nodes)
        tree_view.nodes[key] = dict(node, id=index)
        if key in proofs.steps:
            node['tree'] = index
    for key, (selected, steps) in proofs.steps.items():
        scope, _ = key
        goal = tree_view.nodes[key]['id']
        refs: dict[str, int] = {}
        used = set()
        for number, step in enumerate(steps, 1):
            label = step.get('id', f'step {number}')
            target = tree_view.node(
                (key, number),
                step['claim'],
                'Step',
                f'{label} · {step['role']}\n{step['claim']}',
                scope=scope,
            )
            for ref in step['using']:
                if assumption := re.fullmatch(r'assumption (\d+)', ref):
                    claim = step['assumptions'][int(assumption[1]) - 1]
                    parent = tree_view.node(
                        (key, number, ref),
                        claim,
                        'Assumption',
                        claim,
                        scope=scope,
                    )
                elif ref in refs:
                    parent = refs[ref]
                else:
                    parent = tree_view.node(
                        (scope, ref),
                        ref,
                        'Premise',
                        ref,
                        scope=scope,
                    )
                tree_view.edge(parent, target, 'uses')
                used.add(parent)
            refs[label] = target
        for target in refs.values():
            if target not in used:
                tree_view.edge(target, goal, 'establishes')
        for premise in selected:
            parent = tree_view.nodes[scope, premise]['id']
            if parent not in used:
                tree_view.edge(parent, goal, 'supports')
    return tree_view


# !SECTION


# SECTION: FUNCTIONS


def add_goal(
    graph: Graph,
    scope: str,
    name: str,
    kind: str,
    statement: str,
    row: dict[str, Any],
    rules: dict[str, Any],
) -> int:
    """
    Attach an obligation and its supporting evidence to the graph.

    Parameters
    ----------
    graph : Graph
        Destination view for the obligation.
    scope : str
        Namespace or context that limits the operation.
    name : str
        Identifier to look up or declare.
    kind : str
        Category of declaration or operation.
    statement : str
        Statement to inspect or render.
    row : dict
        Recorded verdict and evidence for the obligation.
    rules : dict
        Rendered rules and formulas indexed by name.

    Returns
    -------
    int
        Identifier of the goal node.
    """
    lines = [statement, row['method'], row['reason']]
    if antecedent := row.get('antecedent'):
        lines.append(f'Antecedent {antecedent}')
    for step in row.get('steps', ()):
        label = step.get('id', step.get('role', 'step'))
        assumptions = {
            f'assumption {i}': f'assumption {i} ({claim})'
            for i, claim in enumerate(step.get('assumptions', ()), 1)
        }
        using = ', '.join(assumptions.get(ref, ref) for ref in step['using'])
        claim = f'{label} · {step['claim']}'
        lines.append(f'{claim} ← {using}' if using else claim)
    goal = graph.node(
        (scope, kind + ' ' + name),
        local(name) if kind != 'goal' else name,
        kind.title(),
        '\n'.join(filter(None, lines)),
        row['status'],
        scope,
    )
    if row['status'] == 'PROVED':
        graph.steps[scope, kind + ' ' + name] = row['selected'], row.get('steps', [])
        for label in row['selected']:
            typ, _, term = label.partition(' ')
            # Named supports have one identifier after the kind. A fact
            # includes its source and a rendered statement, even when the
            # namespace itself is a word such as "rule".
            if ' ' in term:
                typ = 'fact'
            premise = graph.node(
                (scope, label),
                term.split('.', 1)[-1]
                if typ in ('axiom', 'rule', 'definition', 'signature')
                else term or label,
                typ.title(),
                rules.get(term, label),
                scope=scope,
            )
            graph.edge(premise, goal, 'supports')
    return goal


def command(
    argv: list[str],
) -> int:
    """
    Run the graph explorer command.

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
        prog='model explore',
        description="Offline directed graph projections of MODEL's checked reasoning.",
    )
    parser.add_argument('file', type=Path)
    parser.add_argument(
        '--compare',
        type=Path,
        metavar='AFTER',
        help='compare the input ontology with a newer snapshot',
    )
    parser.add_argument('-o', '--output', type=Path, help='write a new file')
    parser.add_argument(
        '--json',
        action='store_true',
        help='emit graph data instead of HTML',
    )
    args = parser.parse_args(argv)
    try:
        data = explore(args.file, compare=args.compare)
        content = (
            json.dumps(data, indent=2, ensure_ascii=False)
            if args.json
            else explorer_html(data)
        )
        if args.output:
            with args.output.open('x', encoding='utf8') as f:
                f.write(content + '\n')
        else:
            print(content)
        return 0
    except (ValueError, OSError, RecursionError) as e:
        print(f'model explore: {e}', file=sys.stderr)
        return 2


def explore(
    path: str | Path,
    *,
    source: str | None = None,
    compare: str | Path | None = None,
) -> dict[str, object]:
    """
    Construct graph views with identifiers local to each view.

    Parameters
    ----------
    path : str or Path
        Ontology location.
    source : str, optional
        In-memory text overriding the file contents.
    compare : str or Path, optional
        Updated ontology to compare against the original input.

    Returns
    -------
    dict[str, object]
        Ontology metadata, status, and graph views.

    Raises
    ------
    ValueError
        If the source cannot be validated.
    """
    path = Path(path).resolve()
    text = read_buffer(path) if source is None else source
    comparison = None
    if compare is not None:
        before = prepare(text, path)
        path = Path(compare).resolve()
        text = read_buffer(path)
        after = prepare(text, path)
        comparison = compare_versions(before, after)
        program = after.program
    else:
        program = checked(text, path)
    report = getattr(program[1], 'schema', {}).get('analogy')
    graphs = [Graph(t) for t in ('Ontology', 'Inferences', 'Proofs')]
    status = ''
    programs = {}
    if not report:
        programs[program[0]] = program
        project(program, program[0], graphs)
    else:
        status = report['status']
        block = next(n for k, _, n in tree(text).mapping() if k == 'analogy')
        fields = {k: v for k, v, _ in block.mapping()}
        maps = Graph('Analogies')
        scopes = {}
        ontology, _, proof = graphs
        for side in ('source', 'target'):
            endpoint = path.parent / fields[side]
            content = read_buffer(endpoint)
            info = report[side]
            if hashlib.sha256(content.encode()).hexdigest() != info['sha256']:
                raise ValueError('ontology changed during comparison')
            scopes[side] = f'{side.title()} · {info['namespace']}'
            endpoint_program = checked(content, endpoint)
            programs[scopes[side]] = endpoint_program
            project(endpoint_program, scopes[side], graphs, search=False)
        for left, right in report['map'].items():
            for side, key in (('source', left), ('target', right)):
                scope = scopes[side]
                name = f'{report[side]['namespace']}.{key}'
                symbol = ontology.nodes.get((scope, name))
                maps.node(
                    (side, key),
                    key,
                    symbol['kind'] if symbol else 'Symbol',
                    name,
                    report['mapping_status'],
                    scope,
                )
            maps.edge(
                maps.nodes['source', left]['id'],
                maps.nodes['target', right]['id'],
                'maps to',
            )
        for row in report['obligations']:
            evidence = '\n'.join(row['selected'])
            item = maps.node(
                ('obligation', len(maps.nodes)),
                row['translated'],
                row['kind'].title(),
                f'{row['source']}\n{row['translated']}\n{row['reason']}\n{evidence}',
                row['status'],
                'Mapping checks',
            )
            for key in row['symbols']:
                maps.edge(maps.nodes['target', key]['id'], item, 'checked in')
        for row in report['transfers']:
            original, translation = (
                add_goal(
                    proof,
                    scopes[side],
                    row['name'],
                    'theorem',
                    row[field],
                    row[side + '_check'],
                    {},
                )
                for side, field in (('source', 'statement'), ('target', 'translated'))
            )
            result = proof.node(
                ('transfer', row['name']),
                row['name'],
                'Transfer',
                f'{row['statement']}\n→ {row['translated']}\n'
                + '\n'.join(row['reasons']),
                row['status'],
                'Comparison',
            )
            proof.edge(original, result, 'original')
            proof.edge(translation, result, 'translation')
        graphs.insert(0, maps)
    dependencies = Graph('Dependencies')
    for scope, linked in programs.items():
        _dependencies(dependencies, scope, linked, graphs[-3:])
    graphs.extend((_proof_trees(graphs[-1]), dependencies))
    if comparison is not None:
        graphs.insert(0, _comparison(comparison))
    views = [g.data() for g in graphs if g.nodes]
    if not views:
        raise ValueError(
            'no object relationships, propositions, or proof goals to explore',
        )
    snapshot: dict[str, object] = dict(
        name=program[0],
        file=path.name,
        status=status,
        views=views,
    )
    if comparison is not None:
        snapshot['comparison'] = comparison
    return snapshot


def explorer_html(
    data: dict[str, object],
) -> str:
    """
    Embed graph data in the bundled explorer template.

    Parameters
    ----------
    data : dict
        Graph report returned by explore.

    Returns
    -------
    str
        Standalone HTML with escaped JSON data.
    """
    template = (
        files('modellang_core').joinpath('explorer.html').read_text(encoding='utf-8')
    )
    return template.replace('/*DATA*/', json.dumps(data).replace('<', '\\u003c'))


def project(
    program: Program,
    scope: str,
    graphs: list[Graph],
    search: bool = True,
) -> dict[str, int]:
    """
    Populate graph views and index their vocabulary.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    scope : str
        Namespace or context that limits the operation.
    graphs : list
        Ontology, inference, and proof views to populate.
    search : bool, optional
        Whether to include proof search results.

    Returns
    -------
    dict
        Index of the vocabulary nodes.
    """
    _, facts, rules, commands = program
    ontology, inference, proofs = graphs
    schema = getattr(facts, 'schema', {})
    signatures = getattr(facts, 'signatures', {})
    classes: set[str] = getattr(facts, 'declared', set())
    vocabulary = {}

    def symbol(
        name: str,
        kind: str | None = None,
    ) -> int:
        """
        Resolve a vocabulary symbol to its graph node.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        kind : str, optional
            Category of declaration or operation.

        Returns
        -------
        int
            Identifier of the matching vocabulary node.
        """
        if name not in vocabulary:
            kind = kind or ('Class' if name in classes else 'Individual')
            vocabulary[name] = ontology.node(
                (scope, name),
                local(name),
                kind,
                name,
                scope=scope,
            )
        return vocabulary[name]

    for name in sorted(classes):
        symbol(name)
    for name, sig in sorted(signatures.items()):
        middle = symbol(name, sig.kind.title())
        ontology.edge(symbol(sig.domain), middle, 'domain')
        ontology.edge(
            middle,
            symbol(sig.range, 'Scalar' if sig.kind == 'attribute' else 'Class'),
            'range',
        )
    for name in sorted(schema.get('individuals', ())):
        symbol(name)
    for name in schema.get('propositions', ()):
        symbol(name, 'Proposition')
    for rule in rules:
        if len(rule.body) == 1:
            p, x, y = rule.body[0]
            q, u, v = rule.head
            if p == q == 'isa' and x == u and x.startswith('?'):
                ontology.edge(symbol(y, 'Class'), symbol(v, 'Class'), 'is a')
    for pred, x, y in sorted(facts):
        sign = '¬' if pred.startswith('¬') else ''
        pred = pred.removeprefix('¬')
        kind = (
            'Class'
            if pred == 'isa'
            else 'Value'
            if y.isdecimal()
            or (pred in signatures and signatures[pred].kind == 'attribute')
            else None
        )
        ontology.edge(
            symbol(x),
            symbol(y, kind),
            sign + ('instance of' if pred == 'isa' else local(pred)),
        )

    base, _ = close(facts, rules)
    rules_by_name = {r.name: str(r) for r in rules}
    for atom, (label, parents) in base.items():
        target = inference.node(
            (scope, atom),
            short(atom),
            'Derived' if parents else 'Fact',
            render(atom) + '\n' + rules_by_name.get(label, label),
            scope=scope,
        )
        inference.nodes[scope, atom]['origin'] = label
        for parent in parents:
            inference.edge(inference.nodes[scope, parent]['id'], target, local(label))
    if (
        search
        and 'formulas' in schema
        and (
            any(k not in ('definition', 'axiom') for k, _, _ in schema['formulas'])
            or any(k in ('theorem', 'prove') for k, _ in commands)
        )
    ):
        formulas = {}
        original = {}
        if source := getattr(facts, 'original', ''):
            for section, _, block in tree(source).mapping():
                if section in ('lemmas', 'theorems', 'axioms'):
                    for key, value, _ in block.mapping():
                        original[schema['namespace'] + '.' + key] = value
        for _, name, t in schema['formulas']:
            try:
                formulas[name] = formula(t)
            except ValueError:
                formulas[name] = original.get(name) or str(t)
        rules_by_name.update(formulas)
        for row in run_search(program):
            add_goal(
                proofs,
                scope,
                row['name'],
                row['kind'],
                formulas.get(row['name'], row['name']),
                row,
                rules_by_name,
            )
    return vocabulary


def short(
    atom: Atom,
) -> str:
    """
    Render an atom with short local names.

    Parameters
    ----------
    atom : tuple
        Predicate and its two arguments.

    Returns
    -------
    str
        Atom with local display names.
    """
    predicate, x, y = atom
    # Domain verbs depend on the qualified predicate, even in a short label.
    sentence = render((predicate, local(x), local(y)))
    name = predicate.removeprefix('¬')
    return sentence.replace(f' has {name} ', f' has {local(name)} ')


# !SECTION
