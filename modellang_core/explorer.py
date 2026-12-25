"""
:mod:`modellang_core.explorer` module.

Offline directed graph projections of MODEL's checked reasoning.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Hashable
from pathlib import Path
from typing import Any, Self

from .analogy import formula, local
from .logic import Atom, Program, close, render
from .search import run_search
from .syntax import tree
from .validation import checked

# SECTION: CLASSES


class Graph:
    """Collect labeled nodes and directed edges for an explorer view."""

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
        self.nodes = {}
        self.edges = {}

    def node(
        self: Self,
        key: Hashable,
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
        key : str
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
        return self.nodes[key]['id']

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

    def data(self: Self) -> dict[str, Any]:
        """
        Export the nodes and edges for rendering.

        Returns
        -------
        dict
            Graph title, nodes and edges.
        """
        return dict(
            title=self.title,
            nodes=list(self.nodes.values()),
            edges=list(self.edges.values()),
        )


# !SECTION


# SECTION: FUNCTIONS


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
    p, x, y = atom
    return render(
        (
            ('¬' if p.startswith('¬') else '') + local(p.removeprefix('¬')),
            local(x),
            local(y),
        ),
    )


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
        Parsed ontology, facts, rules and commands.
    scope : str
        Namespace or context that limits the operation.
    graphs : tuple
        Ontology, inference and proof views to populate.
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
    classes = getattr(facts, 'declared', set())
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
            if pred in signatures and signatures[pred].kind == 'attribute'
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
        if getattr(facts, 'original', ''):
            for section, _, block in tree(facts.original).mapping():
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
            for step in row.get('steps', []):
                proofs.nodes[scope, row['kind'] + ' ' + row['name']]['detail'] += (
                    '\n'
                    + step.get('id', step.get('role', 'step'))
                    + ' · '
                    + step['claim']
                    + ' ← '
                    + ', '.join(step['using'])
                )
    return vocabulary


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
    statement : object
        Statement to inspect or render.
    row : dict
        Recorded verdict and evidence for the obligation.
    rules : sequence
        Horn clauses available for inference.

    Returns
    -------
    int
        Identifier of the goal node.
    """
    detail = '\n'.join(
        filter(
            None,
            [
                statement,
                row['method'],
                row['reason'],
                row.get('antecedent') and 'Antecedent ' + row['antecedent'],
            ],
        ),
    )
    goal = graph.node(
        (scope, kind + ' ' + name),
        local(name) if kind != 'goal' else name,
        kind.title(),
        detail,
        row['status'],
        scope,
    )
    if row['status'] == 'PROVED':
        for label in row['selected']:
            typ, _, term = label.partition(' ')
            premise = graph.node(
                (scope, label),
                local(term)
                if typ in ('axiom', 'rule', 'definition', 'signature')
                else term or label,
                typ.title(),
                rules.get(term, label),
                scope=scope,
            )
            graph.edge(premise, goal, 'supports')
    return goal


def read_buffer(
    path: Path,
) -> str:
    """
    Read a source buffer from a file or standard input.

    Parameters
    ----------
    path : Path
        Location of the source or artifact.

    Returns
    -------
    str
        Source text for graph generation.
    """
    from .modules import BUFFERS

    text = BUFFERS.get().get(path.resolve())
    return path.read_text(encoding='utf8') if text is None else text


def explore(
    path: str | Path,
    *,
    source: str | None = None,
) -> dict[str, object]:
    """
    Construct graph views with identifiers local to each view.

    Parameters
    ----------
    path : str or Path
        Ontology location.
    source : str, optional
        In-memory text overriding the file contents.

    Returns
    -------
    dict[str, object]
        Ontology metadata, status and graph views.

    Raises
    ------
    ValueError
        If the source cannot be validated.
    """
    path = Path(path).resolve()
    text = read_buffer(path) if source is None else source
    program = checked(text, path)
    report = getattr(program[1], 'schema', {}).get('analogy')
    graphs = [Graph(t) for t in ('Ontology', 'Inferences', 'Proofs')]
    status = ''
    if not report:
        project(program, program[0], graphs)
    else:
        status = report['status']
        block = next(n for k, _, n in tree(text).mapping() if k == 'analogy')
        fields = {k: v for k, v, _ in block.mapping()}
        maps = Graph('Analogies')
        vocab = []
        scopes = []
        for side in ('source', 'target'):
            endpoint = path.parent / fields[side]
            source = read_buffer(endpoint)

            if hashlib.sha256(source.encode()).hexdigest() != report[side]['sha256']:
                raise ValueError('ontology changed during comparison')
            scope = side.title() + ' · ' + report[side]['namespace']
            scopes.append(scope)
            vocab.append(project(checked(source, endpoint), scope, graphs, False))
        symbols = list(graphs[0].nodes.values())
        for left, right in report['map'].items():
            ids = []
            for i, key in enumerate((left, right)):
                name = report[('source', 'target')[i]]['namespace'] + '.' + key
                node = vocab[i].get(name)
                kind = symbols[node]['kind'] if node is not None else 'Symbol'
                ids.append(
                    maps.node(
                        (i, key),
                        key,
                        kind,
                        name,
                        report['mapping_status'],
                        scopes[i],
                    ),
                )
            maps.edge(*ids, 'maps to')
        for row in report['obligations']:
            item = maps.node(
                ('obligation', len(maps.nodes)),
                row['translated'],
                row['kind'].title(),
                str(row['source'])
                + '\n'
                + row['translated']
                + '\n'
                + row['reason']
                + '\n'
                + '\n'.join(row['selected']),
                row['status'],
                'Mapping checks',
            )
            for key in row['symbols']:
                maps.edge(maps.nodes[1, key]['id'], item, 'checked in')
        for row in report['transfers']:
            proof = graphs[2]
            pair = [
                add_goal(
                    proof,
                    scopes[i],
                    row['name'],
                    'theorem',
                    row[field],
                    row[side + '_check'],
                    {},
                )
                for i, (side, field) in enumerate(
                    (('source', 'statement'), ('target', 'translated')),
                )
            ]
            result = proof.node(
                ('transfer', row['name']),
                row['name'],
                'Transfer',
                row['statement']
                + '\n→ '
                + row['translated']
                + '\n'
                + '\n'.join(row['reasons']),
                row['status'],
                'Comparison',
            )
            for i, n in enumerate(pair):
                proof.edge(n, result, ('original', 'translation')[i])
        graphs.insert(0, maps)
    views = [g.data() for g in graphs if g.nodes]
    if not views:
        raise ValueError('no object relationships or first-order goals to explore')
    return dict(name=program[0], file=path.name, status=status, views=views)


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
    template = Path(__file__).with_name('explorer.html').read_text(encoding='utf8')
    return template.replace('/*DATA*/', json.dumps(data).replace('<', '\\u003c'))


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
    parser.add_argument('-o', '--output', type=Path, help='write a new file')
    parser.add_argument(
        '--json',
        action='store_true',
        help='emit graph data instead of HTML',
    )
    args = parser.parse_args(argv)
    try:
        data = explore(args.file)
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


# !SECTION
