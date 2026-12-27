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
from collections.abc import Iterator
from fractions import Fraction
from itertools import combinations, pairwise, permutations
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict

from .logic.formulas import Parser
from .logic.horn import ID, Proof, Rule
from .logic.prover import Prover
from .source_syntax import bullets
from .syntax import Facts, Node

if TYPE_CHECKING:
    from .database import Database
    from .modules import Module

# SECTION: CONSTANTS


KINDS = {'implication', 'inheritance', 'equivalence', 'symmetry', 'transitivity'}
METHODS = {'differences', 'recurrence', 'polynomial'}


# !SECTION


# SECTION: CLASSES


class _Sequence(TypedDict):
    """Pair observed terms with the selected discovery methods."""

    values: list[int]
    methods: list[str]


# !SECTION


# SECTION: FUNCTIONS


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
    sequences: dict[str, _Sequence] = {}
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
            sequences[name] = _Sequence(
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
                selected[name] = _Sequence(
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
        if tree in named:
            if kind == 'conjecture':
                raise ValueError('duplicate conjecture ' + statement)
            named[tree].update(goal)
            return
        if len(goals) >= 500:
            raise ValueError('discovery exceeds 500 goals; narrow the scope')
        if kind == 'conjecture':
            goal['named'] = True
            named[tree] = goal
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


def patterns(
    name: str,
    config: _Sequence,
) -> Iterator[dict[str, Any]]:
    """
    Generate candidate patterns and predictions for a sequence.

    Parameters
    ----------
    name : str
        Name of the sequence under consideration.
    config : dict
        Options governing the declaration.

    Yields
    ------
    dict
        One proposed sequence pattern with its prediction.
    """
    values = config['values']
    methods = config['methods']

    def row(
        method: str,
        statement: str,
        prediction: object,
    ) -> dict[str, Any]:
        """
        Describe a sequence pattern and its prediction.

        Parameters
        ----------
        method : str
            Operation selected by the caller.
        statement : str
            Native statement text.
        prediction : object
            Predicted continuation of the sequence.

        Returns
        -------
        dict
            Candidate description and next predicted value.
        """
        return dict(
            kind=method,
            name=name,
            statement=statement,
            english=f'{name} fits {statement} on the supplied terms.',
            status='SUPPORTED',
            support=len(values),
            observations=values,
            prediction=str(prediction),
            attempt='finite observations only',
        )

    if 'recurrence' in methods:
        if len(values) >= 3 and values[0]:
            ratio = Fraction(values[1], values[0])
            if all(b == a * ratio for a, b in pairwise(values)):
                yield row('recurrence', f'a(n) = {ratio} * a(n-1)', ratio * values[-1])
        if (
            len(values) >= 5
            and any(values[:2])
            and all(
                values[i] == values[i - 1] + values[i - 2]
                for i in range(2, len(values))
            )
        ):
            yield row('recurrence', 'a(n) = a(n-1) + a(n-2)', sum(values[-2:]))

    differences = values
    coefficients: list[int] = []
    while len(differences) >= 2 and len(coefficients) <= 6:
        coefficients.append(differences[0])
        if len(set(differences)) == 1:
            break
        differences = [b - a for a, b in pairwise(differences)]
    else:
        return

    degree = len(coefficients) - 1
    import sympy as sp

    n = sp.Symbol('n')
    poly = sp.factor(
        sum(
            sp.binomial(n - 1, i).expand(func=True) * c
            for i, c in enumerate(coefficients)
        ),
    )
    prediction = poly.subs(n, len(values) + 1)
    if 'differences' in methods:
        yield row('differences', f'Δ^{degree} a(n) = {coefficients[-1]}', prediction)
    if 'recurrence' in methods and degree:
        delta = sp.factor(poly - poly.subs(n, n - 1))
        yield row('recurrence', f'a(n) = a(n-1) + ({delta})', prediction)
    if 'polynomial' in methods:
        yield row('polynomial', f'a(n) = {poly}', prediction)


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


def select(
    db: Database,
    text: str,
    at: int | str | None,
    plan: bool,
) -> dict[str, Any]:
    """
    Execute a discovery query against a database snapshot.

    Parameters
    ----------
    db : Database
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
    from .query import row_limit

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
    from .syntax import parse
    from .validation import validated_closure

    _, facts, rules, _ = parse(source, path)
    if not isinstance(facts, Facts) or not hasattr(facts, 'schema'):
        raise ValueError('discovery requires a typed ontology')
    base, _ = validated_closure(facts, rules)
    if not prove and not question:
        Prover(facts, rules).consistent()
    return discover(facts, rules, base, prove or bool(question), question)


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


# !SECTION
