"""
:mod:`modellang_core.discovery` module.

Generate conjectures separately from the premises used to test them.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from fractions import Fraction
from itertools import combinations, permutations
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .language.source import Node, bullets
from .language.syntax import Facts
from .lexical import ID
from .logic.formulas import Parser, normalized
from .math.sequences import METHODS, SequenceConfig, patterns
from .storage.limits import row_limit

if TYPE_CHECKING:
    from .language.resolution import Module
    from .logic.horn import Proof, Rule
    from .logic.proofs.prover import Prover
    from .storage.revision import RevisionStore

# SECTION: CONSTANTS


KINDS = {'implication', 'inheritance', 'equivalence', 'symmetry', 'transitivity'}


# !SECTION


# SECTION: FUNCTIONS


def analyze(
    source: str,
    path: Path | None = None,
    *,
    prove: bool = False,
    question: str | None = None,
) -> list[dict[str, object]]:
    """
    Evaluate discovery requests over the checked ontology.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.
    prove : bool, optional
        Attempt to prove discovered conjectures.
    question : str, optional
        Specific conjecture to investigate. Implies proof checking.

    Returns
    -------
    list[dict[str, object]]
        Discovery records with observations and available verdicts.

    Raises
    ------
    ValueError
        If the source header or discovery request is unsupported.
    """
    from .language.syntax import parse
    from .language.validation import validated_closure

    _, facts, rules, _ = parse(source, path)
    if not isinstance(facts, Facts) or not hasattr(facts, 'schema'):
        raise ValueError('discovery requires a typed ontology')
    base, _ = validated_closure(facts, rules)
    if not prove and not question:
        from .logic.proofs.prover import Prover

        Prover(facts, rules).consistent()
    return discover(facts, rules, base, prove or bool(question), question)


def check_goal(
    prover: Prover,
    tree: tuple[Any, ...],
    row: dict[str, Any],
    base: Proof,
) -> None:
    """
    Check a proposed goal and record its proof outcome.

    Parameters
    ----------
    prover : Prover
        Reasoning context with the current premises.
    tree : tuple
        Parsed conjecture passed to the prover.
    row : dict
        Candidate record updated with the verdict and evidence.
    base : dict
        Inferred facts available before testing the conjecture.
    """
    z = prover.z
    expr = prover.formula(tree, {})
    yes, why = prover.try_unsat(z.Not(expr))
    if yes:
        row.update(
            status='REDUNDANT' if row.get('direct') else 'PROVED',
            attempt='negation unsatisfiable',
            dependencies=why,
        )
        return
    no, other = prover.try_unsat(expr)
    if not no:
        row.update(
            status='UNKNOWN',
            attempt=why or other or 'both truth values consistent',
        )
        return
    row.update(status='REFUTED', attempt='statement unsatisfiable', dependencies=other)
    if tree[0] == '∀' and len(tree[1]) == 1:
        for name, x in sorted(prover.constants.items()):
            case = prover.formula(tree[2], {tree[1][0]: x})
            if prover.try_unsat(case)[0]:
                row['counterexample'] = dict(
                    individual=name,
                    facts=[list(atom) for atom in sorted(base) if atom[1] == name],
                )
                break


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


def command(
    argv: list[str],
) -> int:
    """
    Run the discovery command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(prog='model ' + argv[0])
    parser.add_argument('file', type=Path)
    parser.add_argument('--ask')
    for flag in ('prove', 'explain', 'json'):
        parser.add_argument('--' + flag, action='store_true')
    args = parser.parse_args(argv[1:])
    try:
        rows = analyze(
            args.file.read_text(encoding='utf8'),
            args.file,
            prove=args.prove or argv[0] == 'refute',
            question=args.ask,
        )
        if argv[0] == 'refute':
            rows = [r for r in rows if r['status'] == 'REFUTED']
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        if not rows:
            print('No matching discoveries.')
        for row in rows:
            print(*(row[k] for k in ('status', 'name', 'statement') if row.get(k)))
            if not (args.explain or args.ask):
                continue
            print(f'  {row['english']}')
            if 'trials' in row:
                print(
                    f'  Observed support {row['support']}/{row['trials']}, '
                    f'confidence {row['confidence'] or 'undefined'}',
                )
            if isinstance(proof := row.get('proof'), dict):
                for case in proof['cases']:
                    print(f'  {case['case']} [{case['status']}] {case['detail']}')
                if 'counterexample' in proof:
                    print('  Counterexample', json.dumps(proof['counterexample']))
            if 'prediction' in row and row['status'] != 'REFUTED':
                print('  Predicted next term', row['prediction'])
            if 'attempt' in row:
                print('  Check —', row['attempt'])
            if 'dependencies' in row:
                print('  Premises —', row['dependencies'])
            if isinstance(witness := row.get('counterexample'), dict):
                print('  Counterexample —', witness['individual'])
                for pred, _, value in witness['facts']:
                    print('    is a' if pred == 'isa' else f'    {pred} =', value)
        return 0
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 1


def discover(
    facts: Facts,
    rules: list[Rule],
    base: Proof,
    prove: bool = False,
    question: str | None = None,
) -> list[dict[str, Any]]:
    """
    Generate and assess conjectures within the requested scope.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    base : dict
        Inferred facts available before testing the conjecture.
    prove : bool, optional
        Whether to check candidates against the theory.
    question : object, optional
        Optional candidate to investigate.

    Returns
    -------
    list
        Candidate records with available evidence.

    Raises
    ------
    ValueError
        If the requested discovery operation is unsupported.
    """
    scope = facts.schema['namespace']
    plan = facts.schema.get('discovery', {}).get(scope)
    if not plan:
        raise ValueError('expected discover, sequences or conjectures')
    selected = None
    if question:
        match = re.fullmatch(
            r'What relationships can you discover (?:between|among) (.+?)\??',
            question.strip(),
            re.I,
        )
        if not match:
            raise ValueError(
                'expected What relationships can you discover between ...?',
            )
        selected = set()
        for term in re.split(r',\s*(?:and\s+)?|\s+and\s+', match[1], flags=re.I):
            matches = [
                c
                for c in plan['classes']
                if term.lower() in {c.lower(), c.lower() + 's', c.lower() + 'es'}
            ]
            if len(matches) != 1:
                raise ValueError('unknown or ambiguous class ' + term)
            selected.add(matches[0])
        if len(selected) < 2:
            raise ValueError('name at least two classes')
    rows = []
    if prove:
        from .logic.proofs.prover import Prover

        prover = Prover(facts, rules)
        prover.consistent()
    for goal in plan['goals']:
        if selected and not (goal.get('classes') and set(goal['classes']) <= selected):
            continue
        row = goal.copy()
        tree = row.pop('tree')
        trials, hits = observations(goal, base, scope)
        if 'classes' in row or 'relation' in row:
            support, total = len(hits), len(trials)
            row.update(
                support=support,
                trials=total,
                observations=sorted(hits),
                confidence=str(Fraction(support, total)) if total else None,
                status='SUPPORTED' if total and hits == trials else 'PROPOSED',
            )
        else:
            row['status'] = 'PROPOSED'
        if prove:
            check_goal(prover, tree, row, base)
        elif row.get('direct'):
            row['status'] = 'REDUNDANT'
        rows.append(row)
    if selected:
        return rows
    proofs = facts.schema.get('induction', {}).get(scope, {}).get('proofs', [])
    for name, config in plan['sequences'].items():
        for row in patterns(name, config):
            if prove and row['kind'] == 'polynomial':
                proof = next((p for p in proofs if p.get('sequence') == name), None)
                if proof:
                    row.update(
                        status=proof['status'],
                        attempt='mathematical induction',
                        proof=proof,
                    )
            rows.append(row)
    return rows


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


def observations(
    goal: dict[str, Any],
    base: Proof,
    scope: str,
) -> (
    tuple[set[str], set[str]]
    | tuple[set[tuple[str, str]], set[tuple[str, str]]]
    | tuple[set[tuple[str, str, str]], set[tuple[str, str, str]]]
):
    """
    Partition observed instances for a proposed relationship.

    Parameters
    ----------
    goal : dict
        Proposed relationship and participating classes.
    base : dict
        Inferred facts available before testing the conjecture.
    scope : str
        Namespace or context that limits the operation.

    Returns
    -------
    tuple
        Two sets of supporting or conflicting observations.
    """
    names = goal.get('classes')
    if names:
        groups = [
            {x for p, x, y in base if p == 'isa' and y == scope + '.' + name}
            for name in names
        ]
        left = groups[0]
        right = set.intersection(*groups[1:])
        return (left if goal['kind'] != 'equivalence' else left | right), left & right
    if not (relation := goal.get('relation')):
        return set(), set()
    pairs = {(x, y) for p, x, y in base if p == relation}
    if goal['kind'] == 'symmetry':
        return pairs, {(x, y) for x, y in pairs if (y, x) in pairs}
    successors: defaultdict[str, set[str]] = defaultdict(set)
    for x, y in pairs:
        successors[x].add(y)
    triples = {(x, y, z) for x, y in pairs for z in successors.get(y, ())}
    return triples, {(x, y, z) for x, y, z in triples if (x, z) in pairs}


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


def select(
    db: RevisionStore,
    text: str,
    at: int | str | None,
    plan: bool,
) -> dict[str, Any]:
    """
    Execute a discovery query against a database snapshot.

    Parameters
    ----------
    db : RevisionStore
        Open database containing the requested revision.
    text : str
        Source text to interpret.
    at : object
        Revision or time at which to evaluate the query.
    plan : bool
        Whether to describe the query plan.

    Returns
    -------
    dict
        Query results or planning information.

    Raises
    ------
    ValueError
        If the query is outside the discovery grammar.
    """
    m = re.fullmatch(
        rf'DISCOVER (IMPLICATIONS|EQUIVALENCES|INHERITANCE|SYMMETRY|TRANSITIVITY|CONJECTURES|ALL) FROM ({ID})(?: AS OF (\d+))?(?: WHERE confidence >= (\d+(?:\.\d+)?))?(?: ORDER BY (support|confidence)(?: (ASC|DESC))?)?(?: LIMIT (\d+))?',
        text,
        re.I,
    )
    if not m:
        raise ValueError('invalid DISCOVER query')
    kind, scope, v, threshold, order, direction, limit = m.groups()
    if at is not None and v:
        raise ValueError('choose --at or AS OF')
    limit = row_limit(limit)
    result, bindings = db._report(scope, v or at, 'bindings')
    kind = kind.lower().removesuffix('s')
    rows = bindings.get('discoveries')
    if not isinstance(rows, list):
        raise ValueError('no discoveries stored for this revision')
    if kind != 'all':
        rows = [
            r
            for r in rows
            if r['kind'] == kind
            or (kind == 'inheritance' and r.get('inheritance'))
            or (kind == 'conjecture' and r.get('named'))
        ]
    if threshold:
        t = Fraction(threshold)
        if t > 1:
            raise ValueError('confidence must be in [0,1]')
        rows = [
            r
            for r in rows
            if r.get('confidence') is not None and Fraction(r['confidence']) >= t
        ]
    if order:
        key = order.lower()
        known = [r for r in rows if r.get(key) is not None]
        rows = sorted(
            known,
            key=lambda r: Fraction(r[key]),
            reverse=(direction or '').upper() == 'DESC',
        ) + [r for r in rows if r.get(key) is None]
    if plan:
        result['plan'] = 'read revision discoveries and filter exact fractions'
    else:
        result['rows'] = rows[:limit]
    return result


# !SECTION
