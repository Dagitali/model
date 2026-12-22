"""
Structural suggestions and one-way, independently checked theory mappings.
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from .certificates import checked
from .contexts import bullets
from .logic import Rule
from .prover import Prover
from .search import solve
from .syntax import tree

ALLOWED = set(
    'version ontology namespace classes individuals attributes relations instances instance_of is_a has_a properties facts rules definitions axioms lemmas theorems strategies prove proofs provenance citations base_uri uris'.split(),
)


def require(
    test,
    msg,
):
    if not test:
        raise ValueError(msg)


def local(
    name,
):
    return name.split('.')[-1]


def replace(
    t,
    mapping,
):
    if isinstance(t, tuple):
        return tuple(replace(a, mapping) for a in t)
    return mapping.get(t, t)


def normalized(
    t,
):
    names = {}

    def walk(
        x,
    ):
        if isinstance(x, tuple):
            return tuple(walk(a) for a in x)
        if isinstance(x, str) and x.startswith('?'):
            return names.setdefault(x, '?' + str(len(names)))
        return x

    return walk(t)


def formula(
    t,
    alias='',
):
    def term(
        x,
    ):
        if '.' in x:
            return alias + local(x)
        return x

    op, *args = t
    if op == 'atom':
        pred, x, y = args
        if pred == 'isa':
            return f'{term(y)}({term(x)})'
        return f'{term(pred)}({term(x)}, {term(y)})'
    if op in ('∀', '∃'):
        return f'({op} {', '.join(args[0])}. {formula(args[1], alias)})'
    if op == '¬':
        return '¬' + formula(args[0], alias)
    if op in ('=', '≠'):
        return f'({term(args[0])} {op} {term(args[1])})'
    require(op in ('⇒', '⇔', '∧', '∨'), 'unsupported theorem operator ' + op)
    return f'({formula(args[0], alias)} {op} {formula(args[1], alias)})'


class Theory:
    def __init__(
        self,
        path,
    ):
        from .modules import BUFFERS

        self.path = Path(path).resolve()
        text = BUFFERS.get().get(self.path)
        if text is None:
            text = self.path.read_text(encoding='utf8')
        for header, _, node in tree(text).mapping():
            node.check(header in ALLOWED, 'unsupported analogy section ' + header)
        _, facts, rules, commands = checked(text, self.path)
        require(
            hasattr(facts, 'module') and facts.module.minor >= 4,
            'analogy requires first-order MODEL 0.4 or later',
        )
        require(
            all(k == 'prove' for k, _ in commands),
            'use named first-order theorems for transfer',
        )
        self.ns = facts.module.namespace
        self.info = dict(
            namespace=self.ns,
            file=self.path.name,
            sha256=hashlib.sha256(text.encode()).hexdigest(),
        )
        self.prover = Prover(facts, rules)
        self.types = {k: 'class' for k in self.prover.classes}
        self.types.update({k: 'individual' for k in self.prover.constants})
        self.types.update({k: s.kind for k, s in facts.signatures.items()})
        require(self.types, 'no object vocabulary to compare')
        if 'attribute' in self.types.values():
            require(
                facts.module.minor >= 17,
                'attribute mappings require version 0.17 or later',
            )
        self.features = set()
        self.premises = []
        self.goals = {}
        for k, s in sorted(facts.signatures.items()):
            data = (k, s.domain, s.range, s.minimum, s.maximum)
            self.features.add(('signature', *data))
            self.premises.append(('signature', k, data))
        for a in sorted(facts):
            self.features.add(('fact', *a))
            self.premises.append(('fact', facts[a], ('atom', *a)))
        for r in rules:
            self.features.add(normalized(('rule', r.body, r.head)))
            self.premises.append(('rule', r.name, r))
        for kind, name, t in facts.schema['formulas']:
            require(
                t[0] not in ('math', 'symbolic'),
                'only object formulas are supported in analogy plans',
            )
            if kind in ('axiom', 'definition'):
                self.features.add(normalized(('formula', t)))
                self.premises.append((kind, name, t))
            else:
                self.goals[local(name)] = t

    def qualify(
        self,
        k,
    ):
        full = self.ns + '.' + k
        require(full in self.types, 'unknown symbol ' + full)
        return full


def bind(
    a,
    b,
    pairs,
    complete,
):
    mapping = {a.qualify(x): b.qualify(y) for x, y in pairs.items()}
    require(len(set(mapping.values())) == len(mapping), 'mapping must be injective')
    for x, y in mapping.items():
        require(
            a.types[x] == b.types[y],
            'incompatible symbol kinds for ' + x + ' and ' + y,
        )
        if a.types[x] == 'attribute':
            require(
                a.prover.signatures[x].range == b.prover.signatures[y].range,
                'incompatible attribute types',
            )
    missing = a.types.keys() - mapping.keys()
    require(
        not complete or not missing,
        'unmapped symbols: ' + ', '.join(sorted(missing)),
    )
    return mapping


def profiles(
    theory,
):
    dependencies = {}
    # Include argument positions, repeated references and edge direction.
    profiles = {x: Counter() for x in theory.types}
    for feature in sorted(theory.features, key=repr):
        involved = set()

        def visit(
            t,
            involved=involved,
        ):
            if isinstance(t, tuple):
                for child in t:
                    visit(child)
            elif t in theory.types:
                involved.add(t)

        visit(feature)
        dependencies[feature] = involved
        for x in involved:
            profile = replace(
                feature,
                {k: ('here' if k == x else theory.types[k]) for k in involved},
            )
            profiles[x][profile] += 1
    return profiles, dependencies


def suggest_analogies(
    source: str | Path,
    target: str | Path,
    *,
    pins: dict[str, str] | None = None,
    limit: int = 5,
) -> dict[str, object]:
    """
    Rank candidate symbol mappings between two theories.

    Parameters
    ----------
    source : str or Path
        Source ontology file.
    target : str or Path
        Independent target ontology file.
    pins : dict, optional
        Required source-to-target symbol pairs.
    limit : int, optional
        Maximum candidates to return, from one through twenty.

    Returns
    -------
    dict[str, object]
        Ranked proposals with tie and pruning information.

    Raises
    ------
    ValueError
        If the theories, pins or search limits are incompatible.
    """
    a, b = Theory(source), Theory(target)
    require(1 <= limit <= 20, 'limit must be 1 through 20')
    require(
        len(a.types) <= 32 and len(b.types) <= 64,
        'suggestion limit is 32 source and 64 target symbols',
    )
    require(a.path != b.path, 'choose two independent ontology files')
    seed = bind(a, b, pins or {}, False)
    require(
        not (Counter(a.types.values()) - Counter(b.types.values())),
        'not enough matching target symbols for an injective map',
    )
    left, dependencies = profiles(a)
    right, _ = profiles(b)
    choices = {
        x: sorted(
            y
            for y in b.types
            if b.types[y] == kind
            and (
                kind != 'attribute'
                or a.prover.signatures[x].range == b.prover.signatures[y].range
            )
        )
        for x, kind in a.types.items()
    }
    orders = sorted(
        a.types.keys() - seed.keys(),
        key=lambda x: (len(choices[x]), -sum(left[x].values()), x),
    )
    weights = {
        (x, y): sum((left[x] & right[y]).values()) for x in orders for y in choices[x]
    }
    # A feature contributes once, when its last symbol is bound.
    position = {x: i for i, x in enumerate(orders)}
    ready = {i: [] for i in range(-1, len(orders))}
    for feature, symbols in dependencies.items():
        last = max((position.get(x, -1) for x in symbols), default=-1)
        ready[last].append(feature)

    def score(
        stage,
        mapping,
    ):
        return sum(replace(t, mapping) in b.features for t in ready[stage])

    beam = [(seed, 0, score(-1, seed))]
    pruned = False
    for stage, x in enumerate(orders):
        expanded = []
        for mapping, weight, matched in beam:
            for y in choices[x]:
                if y in mapping.values():
                    continue
                current = mapping | {x: y}
                local_weight = weight + weights[x, y]
                expanded.append(
                    (matched + score(stage, current), local_weight, current),
                )
        expanded.sort(key=lambda r: (-r[0], -r[1], tuple(r[2].values())))
        pruned |= len(expanded) > 64
        beam = [(m, w, count) for count, w, m in expanded[:64]]
    require(beam, 'no compatible mapping found')
    ranked = []
    for mapping, w, matched in beam:
        ranked.append(
            dict(
                map={local(k): local(v) for k, v in sorted(mapping.items())},
                matched=matched,
                features=len(a.features),
                neighborhood=w,
            ),
        )
    tied = sum(
        (r['matched'], r['neighborhood'])
        == (ranked[0]['matched'], ranked[0]['neighborhood'])
        for r in ranked
    )
    return dict(
        source=a.info,
        target=b.info,
        status='PROPOSED',
        best_ties=tied,
        pruned=pruned,
        candidates=ranked[:limit],
    )


def check(
    prover,
    expr,
):
    # The fresh replay in solve() uses only premises in this prover.
    row = solve(prover, 'obligation', '', expr)
    return {k: row[k] for k in ('status', 'method', 'selected', 'reason')}


def nonvacuous(
    prover,
    expr,
):
    z = prover.z
    while z.is_quantifier(expr) and expr.is_forall():
        args = [
            z.FreshConst(expr.var_sort(i), 'witness') for i in range(expr.num_vars())
        ]
        expr = z.substitute_vars(expr.body(), *reversed(args))
    if not z.is_implies(expr):
        return 'not applicable'
    impossible, _ = prover.try_unsat(expr.arg(0))
    return (
        'impossible'
        if impossible
        else 'unknown'
        if impossible is None
        else 'satisfiable'
    )


def verify_analogy(
    source: str | Path,
    target: str | Path,
    mapping: dict[str, str],
    *,
    theorems: list[str] | None = None,
) -> dict[str, object]:
    """
    Check a proposed mapping and selected transfers.

    Parameters
    ----------
    source : str or Path
        Source ontology file.
    target : str or Path
        Independent target ontology file.
    mapping : dict
        Source symbols mapped to target names.
    theorems : list of str, optional
        Named source goals. Defaults to all goals.

    Returns
    -------
    dict[str, object]
        Verification status and evidence for transferred goals.

    Raises
    ------
    ValueError
        If a symbol or requested theorem is invalid.
    """
    a, b = Theory(source), Theory(target)
    require(a.path != b.path, 'choose two independent ontology files')
    rename = bind(a, b, mapping, True)
    names = sorted(a.goals) if theorems is None else list(theorems)
    require(
        len(set(names)) == len(names) and set(names) <= a.goals.keys(),
        'unknown or duplicate source theorem',
    )

    def references(
        term,
    ):
        if isinstance(term, tuple):
            for child in term:
                yield from references(child)
        elif term in rename:
            yield local(rename[term])

    obligations = []
    for kind, label, t in a.premises:
        if kind == 'signature':
            key, domain, rng, lo, hi = replace(t, rename)
            sig = b.prover.signatures[key]
            same = (domain, rng, lo, hi) == (
                sig.domain,
                sig.range,
                sig.minimum,
                sig.maximum,
            )
            result = dict(
                status='PROVED' if same else 'MISMATCH',
                method='signature comparison',
                selected=[key],
                reason='' if same else 'domain, range or cardinality differs',
            )
            statement = (
                f'{key} : {domain} → {rng} [{lo}..{hi if hi is not None else '*'}]'
            )
        elif kind == 'rule':
            r = Rule(t.name, replace(t.body, rename), replace(t.head, rename))
            statement = str(r).split(': ', 1)[1]
            result = check(b.prover, b.prover.rule(r))
        else:
            translated = replace(t, rename)
            statement = formula(translated)
            result = check(b.prover, b.prover.formula(translated, {}))
        obligations.append(
            dict(
                kind=kind,
                source=label,
                translated=statement,
                symbols=sorted(
                    set(references((t.body, t.head) if kind == 'rule' else t)),
                ),
                **result,
            ),
        )
    preserved = all(r['status'] == 'PROVED' for r in obligations)
    transfers = []
    for name in names:
        t = a.goals[name]
        mapped = replace(t, rename)
        src = a.prover.formula(t, {})
        dst = b.prover.formula(mapped, {})
        original = check(a.prover, src)
        target_check = check(b.prover, dst)
        original['antecedent'] = nonvacuous(a.prover, src)
        target_check['antecedent'] = nonvacuous(b.prover, dst)
        reasons = []
        if not preserved:
            reasons.append('unverified mapping')
        for side, item in (('source', original), ('target', target_check)):
            if item['status'] != 'PROVED':
                reasons.append(side + ' ' + item['status'])
            if item['antecedent'] in ('impossible', 'unknown'):
                reasons.append(side + ' antecedent ' + item['antecedent'])
        transfers.append(
            dict(
                name=name,
                statement=formula(t),
                translated=formula(mapped),
                target_formula=formula(mapped, 'domain.'),
                source_check=original,
                target_check=target_check,
                status='BLOCKED' if reasons else 'TRANSFERRED',
                reasons=reasons,
            ),
        )
    return dict(
        source=a.info,
        target=b.info,
        map=dict(sorted(mapping.items())),
        matched=sum(replace(t, rename) in b.features for t in a.features),
        features=len(a.features),
        mapping_status='VERIFIED' if preserved else 'UNVERIFIED',
        obligations=obligations,
        transfers=transfers,
        status='VERIFIED'
        if preserved and all(t['status'] == 'TRANSFERRED' for t in transfers)
        else 'BLOCKED',
    )


def evaluate_plan(
    node,
    path,
):
    require(path, 'analogy plans require an input file path')
    fields = {k: (v, n) for k, v, n in node.mapping()}
    require(
        {'source', 'target', 'map'}
        <= fields.keys()
        <= {'source', 'target', 'map', 'theorems'},
        'expected source, target, map and optional theorems',
    )

    def endpoint(
        key,
    ):
        rel = Path(fields[key][0])
        root = Path(path).resolve().parent
        file = (root / rel).resolve()
        require(
            not rel.is_absolute()
            and file.is_relative_to(root)
            and file.suffix == '.model',
            'expected relative .model path inside the plan directory',
        )
        return file

    pairs = {k: v for k, v, n in fields['map'][1].mapping() if n.leaf()}
    goals = list(bullets(fields['theorems'][1])) if 'theorems' in fields else None
    require(goals is None or goals, 'empty theorem list')
    return verify_analogy(endpoint('source'), endpoint('target'), pairs, theorems=goals)


def display(
    report,
):
    print(
        f'{report['mapping_status']} mapping {report['source']['namespace']} → {report['target']['namespace']}',
    )
    for item in report['obligations']:
        print(f'  {item['status']} {item['kind']} {item['translated']}')
    for row in report['transfers']:
        print(f'{row['status']} {row['name']} {row['translated']}')
        if row['reasons']:
            print('  ' + ', '.join(row['reasons']))


def relative(
    file,
    base,
):
    path = Path(file).resolve()
    root = Path(base).resolve().parent
    require(
        path.is_relative_to(root) and path.suffix == '.model',
        'place output in the same directory as, or above, its .model inputs',
    )
    name = path.relative_to(root).as_posix()
    require(
        not name.startswith(('std.', 'pkg.')) and not any(c in name for c in '#\n\r\t'),
        'unsupported relative filename',
    )
    return name


def plan_text(
    source,
    target,
    mapping,
    path,
):
    lines = [
        'ontology: ProposedAnalogy',
        'version: 0.27',
        'analogy:',
        '  source: ' + relative(source, path),
        '  target: ' + relative(target, path),
        '  map:',
    ]
    return (
        '\n'.join(lines + [f'    {x}: {y}' for x, y in sorted(mapping.items())]) + '\n'
    )


def read_plan(
    path,
):
    p = Path(path).resolve()
    text = p.read_text(encoding='utf8')
    _, facts, _, _ = checked(text, p)
    report = getattr(facts, 'schema', {}).get('analogy')
    require(report, 'expected a standalone analogy plan')
    block = next(n for k, _, n in tree(text).mapping() if k == 'analogy')
    target = next(v for k, v, _ in block.mapping() if k == 'target')
    return report, p.parent / target


def transfer_analogy(
    plan: str | Path,
    output: str | Path | None = None,
) -> str:
    """
    Generate rechecked target theorems from a verified plan.

    Parameters
    ----------
    plan : str or Path
        Analogy plan file.
    output : str or Path, optional
        Intended destination used to compute relative imports.

    Returns
    -------
    str
        Generated source, ready for the caller to save.

    Raises
    ------
    ValueError
        If verification fails or the plan transfers no goals.
    """
    from .search import run_search

    report, target = read_plan(plan)
    require(
        report['status'] == 'VERIFIED',
        'transfer blocked. Inspect model analogy verify for details',
    )
    require(report['transfers'], 'no source theorems to transfer')
    name = (
        'Transferred'
        if report['target']['namespace'] != 'Transferred'
        else 'Translated'
    )
    base = Path(output or plan).resolve()
    lines = [
        f'ontology: {name}',
        'version: 0.27',
        'imports:',
        '  domain: ' + relative(target, base),
        'theorems:',
    ]
    lines.extend(f'  {r['name']}: {r['target_formula']}' for r in report['transfers'])
    text = '\n'.join(lines) + '\n'
    program = checked(text, base)
    require(
        all(row['status'] == 'PROVED' for row in run_search(program)),
        'target-only recheck failed',
    )
    return text


def command(
    argv,
):
    parser = argparse.ArgumentParser(prog='model analogy', description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    propose = actions.add_parser(
        'suggest',
        help='rank structurally similar symbol mappings',
    )
    propose.add_argument('source', type=Path)
    propose.add_argument('target', type=Path)
    propose.add_argument('--pin', action='append', default=[], metavar='SOURCE=TARGET')
    propose.add_argument('--limit', type=int, default=5)
    propose.add_argument(
        '--rank',
        type=int,
        help='rank to save as a plan, starting at 1',
    )
    propose.add_argument(
        '-o',
        '--output',
        type=Path,
        help='write a new comparison plan',
    )
    verify = actions.add_parser('verify', help='check a comparison plan')
    verify.add_argument('plan', type=Path)
    verify.add_argument('--json', action='store_true')
    export = actions.add_parser(
        'transfer',
        help='generate rechecked target-only theorems',
    )
    export.add_argument('plan', type=Path)
    export.add_argument('-o', '--output', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'verify':
            report, _ = read_plan(args.plan)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                display(report)
            return 0 if report['status'] == 'VERIFIED' else 1
        if args.action == 'suggest':
            pins = {}
            for pair in args.pin:
                k, sep, v = pair.partition('=')
                require(
                    k and sep and v and k not in pins,
                    'use unique --pin Source=Target',
                )
                pins[k] = v
            report = suggest_analogies(
                args.source,
                args.target,
                pins=pins,
                limit=args.limit,
            )
            if args.output:
                require(
                    args.rank is not None or report['best_ties'] == 1,
                    'multiple best candidates. Choose --rank or supply a --pin',
                )
                rank = 1 if args.rank is None else args.rank
                require(
                    1 <= rank <= len(report['candidates']),
                    'rank outside returned candidates',
                )
                text = plan_text(
                    args.source,
                    args.target,
                    report['candidates'][rank - 1]['map'],
                    args.output,
                )
            else:
                require(args.rank is None, '--rank requires an output file')
                text = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
        else:
            text = transfer_analogy(args.plan, args.output)
        if args.output:
            with args.output.open('x', encoding='utf8') as f:
                f.write(text)
        else:
            sys.stdout.write(text)
        return 0
    except (ValueError, OSError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
