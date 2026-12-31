"""
:mod:`modellang_core.discovery.conjectures` module.

Validate discovery options and generate bounded candidate statements.
"""

from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations, permutations
from typing import TYPE_CHECKING, Any

from ..language.source import Node, bullets
from ..lexical import ID
from ..logic.formulas import Parser, normalized
from ..math.sequences import METHODS, SequenceConfig

if TYPE_CHECKING:
    from ..language.declarations import Module
    from ..language.syntax import Facts
    from ..logic.horn import Rule

# SECTION: CONSTANTS


KINDS = {'implication', 'inheritance', 'equivalence', 'symmetry', 'transitivity'}


# !SECTION


# SECTION: FUNCTIONS


def choices(
    node: Node,
    allowed: set[str],
) -> list[str]:
    """
    Validate the selected discovery options.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.
    allowed : sequence
        Permitted names or fields.

    Returns
    -------
    list
        Selected options in input order.
    """
    items = list(bullets(node))
    unique = set(items)
    node.check(
        items and unique <= allowed and len(unique) == len(items),
        'expected distinct choices from ' + ', '.join(sorted(allowed)),
    )
    return items


def fields(
    node: Node,
    allowed: set[str],
) -> dict[str, tuple[str, Node]]:
    """
    Read permitted discovery fields and their source locations.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.
    allowed : sequence
        Permitted names or fields.

    Returns
    -------
    dict
        Field values with their source nodes.
    """
    data = {k: (v, n) for k, v, n in node.mapping()}
    node.check(
        data.keys() <= allowed,
        'unexpected discovery field ' + ', '.join(sorted(data.keys() - allowed)),
    )
    return data


def prepare(
    module: Module,
    facts: Facts,
    rules: list[Rule],
) -> dict[str, Any]:
    """
    Prepare a discovery plan from the linked theory.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.

    Returns
    -------
    dict
        Candidate generation settings for the theory.
    """
    blocks = module.graph_blocks
    sequences: dict[str, SequenceConfig] = {}
    goals: list[dict[str, Any]] = []
    scope = None
    kinds: list[str] = []
    prefix = module.namespace + '.'
    classes = {k for k, v in module.symbols.items() if v == 'class'}
    edges = {
        (r.body[0][2], r.head[2])
        for r in rules
        if len(r.body) == 1
        and r.body[0][0] == r.head[0] == 'isa'
        and r.head[1].startswith('?')
        and r.head[1] == r.body[0][1]
    }
    parents_by_child: defaultdict[str, set[str]] = defaultdict(set)
    for a, b in edges:
        parents_by_child[a].add(b)
    reach = set()
    for c in classes:
        start = prefix + c
        pending = [start]
        while pending:
            for parent in parents_by_child.get(pending.pop(), ()):
                if (start, parent) not in reach:
                    reach.add((start, parent))
                    pending.append(parent)
    if 'sequences' in blocks:
        for name, _, node in blocks['sequences'].mapping():
            raw = fields(node, {'values'}).get('values', ('',))[0]
            node.check(
                re.fullmatch(ID, name)
                and re.fullmatch(r'\[\s*-?\d+(?:\s*,\s*-?\d+)+\s*\]', raw),
                'expected named integer sequence with at least two terms',
            )
            sequences[name] = SequenceConfig(
                values=list(map(int, raw[1:-1].split(','))),
                methods=sorted(METHODS),
            )
    if 'discover' in blocks:
        opts = fields(blocks['discover'], {'scope', 'relationships', 'sequences'})
        if 'scope' in opts:
            scope, node = opts['scope']
            node.check(scope in classes, 'unknown local discovery scope ' + scope)
            classes = {
                c
                for c in classes
                if c == scope or (prefix + c, prefix + scope) in reach
            }
        if 'relationships' in opts:
            kinds = choices(opts['relationships'][1], KINDS)
        elif 'scope' in opts:
            kinds = ['implication', 'equivalence']
        if 'sequences' in opts:
            selected = {}
            for name, _, node in opts['sequences'][1].mapping():
                node.check(name in sequences, 'unknown sequence ' + name)
                config = fields(node, {'methods'})
                selected[name] = SequenceConfig(
                    values=sequences[name]['values'],
                    methods=choices(config['methods'][1], METHODS),
                )
            sequences = selected
    names = sorted(classes)
    named: dict[tuple[Any, ...], dict[str, Any]] = {}

    def add(
        kind: str,
        statement: str,
        english: str,
        **meta: object,
    ) -> None:
        """
        Register a candidate statement and its metadata.

        Parameters
        ----------
        kind : str
            Category of declaration or operation.
        statement : str
            Native statement text.
        english : str
            Natural language form of the candidate.
        **meta : dict
            Additional fields for the discovery record.

        Raises
        ------
        ValueError
            If the candidate count exceeds the discovery limit.
        """
        tree = Parser(statement, module, facts.signatures).parse()
        goal = dict(kind=kind, statement=statement, english=english, tree=tree, **meta)
        key = normalized(tree)
        if key in named:
            if kind == 'conjecture':
                raise ValueError('duplicate conjecture ' + statement)
            named[key].update(goal)
            return
        if len(goals) >= 500:
            raise ValueError('discovery exceeds 500 goals; narrow the scope')
        if kind == 'conjecture':
            goal['named'] = True
            named[key] = goal
        goals.append(goal)

    if 'conjectures' in blocks:
        for name, _, node in blocks['conjectures'].mapping():
            config = fields(node, {'statement', 'strategy'})
            statement = config.get('statement', ('',))[0]
            node.check(
                re.fullmatch(ID, name)
                and statement
                and config.get('strategy', ('automatic',))[0] == 'automatic',
                'expected named statement with automatic strategy',
            )
            with config['statement'][1].locate_errors():
                add('conjecture', statement, statement, name=name)
    if {'implication', 'inheritance'}.intersection(kinds):
        kind = 'implication' if 'implication' in kinds else 'inheritance'
        for a, b in permutations(names, 2):
            edge = prefix + a, prefix + b
            if kind == 'inheritance' and edge not in reach:
                continue
            add(
                kind,
                f'∀ ?x. {a}(?x) ⇒ {b}(?x)',
                f'Every {a} is {'an' if b[:1].lower() in 'aeiou' else 'a'} {b}.',
                classes=[a, b],
                direct=edge in edges,
                inheritance=edge in reach,
            )
    if 'equivalence' in kinds:
        for a, b in combinations(names, 2):
            add(
                'equivalence',
                f'∀ ?x. {a}(?x) ⇔ {b}(?x)',
                f'{a} and {b} have exactly the same members.',
                classes=[a, b],
            )
        for a in names:
            parents = [b for b in names if b != a and (prefix + a, prefix + b) in edges]
            for b, c in combinations(parents, 2):
                add(
                    'equivalence',
                    f'∀ ?x. {a}(?x) ⇔ ({b}(?x) ∧ {c}(?x))',
                    f'An object is a {a} exactly when it is both a {b} and a {c}.',
                    classes=[a, b, c],
                )
    for key, sig in sorted(module.signatures.items()):
        if (
            sig.kind != 'relation'
            or sig.domain != sig.range
            or sig.domain[len(prefix) :] not in classes
        ):
            continue
        r = key[len(prefix) :]
        if 'symmetry' in kinds:
            add(
                'symmetry',
                f'∀ ?x, ?y. {r}(?x, ?y) ⇒ {r}(?y, ?x)',
                f'{r} is symmetric.',
                relation=key,
            )
        if 'transitivity' in kinds:
            add(
                'transitivity',
                f'∀ ?x, ?y, ?z. {r}(?x, ?y) ∧ {r}(?y, ?z) ⇒ {r}(?x, ?z)',
                f'{r} is transitive.',
                relation=key,
            )
    return dict(
        sequences=sequences,
        goals=goals,
        scope=scope,
        relationships=kinds,
        classes=names,
    )


# !SECTION
