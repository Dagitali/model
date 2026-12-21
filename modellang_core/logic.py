"""Shared logic and original line-oriented parser."""

import re
from dataclasses import dataclass

ID = r'[A-Za-z_][A-Za-z_0-9]*'
TERM = rf'(?:\??{ID}|0|[1-9][0-9]*)'
Atom = tuple[str, str, str]


def variables(atoms):
    return {t for atom in atoms for t in atom if t.startswith('?')}


def substitute(atom, env):
    return tuple(env.get(t, t) for t in atom)


def opposite(atom):
    p, x, y = atom
    return (p[1:] if p.startswith('¬') else '¬' + p, x, y)


def verdict(proof, goal):
    if goal in proof:
        return 'PROVED'
    return 'DISPROVED' if opposite(goal) in proof else 'UNKNOWN'


def counterexample(index, rule):
    # A universal needs a real witness, never a hypothetical instance.
    for env, parents in matches(rule.body, index):
        target = substitute(opposite(rule.head), env)
        if target in index.get(target[0], ()):
            return (*parents, target)
    return None


SCIENCE_VERBS = {
    'StdCategory.object_of': ('is an object of', 'is not an object of'),
    'StdCategory.morphism_of': ('is a morphism of', 'is not a morphism of'),
    'StdCategory.source': ('has source', 'does not have source'),
    'StdCategory.target': ('has target', 'does not have target'),
    'StdCategory.identity': ('has identity', 'does not have identity'),
    'StdCategory.inverse_of': ('is inverse to', 'is not inverse to'),
    'StdCategory.first': ('starts with', 'does not start with'),
    'StdCategory.second': ('continues with', 'does not continue with'),
    'StdCategory.result': ('yields', 'does not yield'),
    'StdCategory.satisfies': ('satisfies', 'does not satisfy'),
    'StdComputerScience.uses': ('uses', 'does not use'),
    'StdComputerScience.input': ('has input', 'does not have input'),
    'StdComputerScience.satisfies': ('satisfies', 'does not satisfy'),
    'StdComputerScience.requires': ('requires', 'does not require'),
    'StdComputerScience.worst_case': (
        'has worst-case complexity',
        'does not have worst-case complexity',
    ),
    'StdComputerScience.probe_complexity': (
        'has worst-case probe complexity',
        'does not have worst-case probe complexity',
    ),
    'StdComputerScience.result_index': ('returns index', 'does not return index'),
    'StdComputerScience.probes': ('has probe count', 'does not have probe count'),
    'StdComputerScience.probe_limit': ('has probe limit', 'does not have probe limit'),
    'StdComputerScience.length': ('has length', 'does not have length'),
    'StdAstronomy.orbits': ('orbits', 'does not orbit'),
    'StdAstronomy.in_system_of': (
        'belongs to the system of',
        'does not belong to the system of',
    ),
    'StdAstronomy.has_satellite': (
        'has the natural satellite',
        'does not have the natural satellite',
    ),
    'StdAstronomy.mean_distance': ('has mean distance', 'does not have mean distance'),
    'StdAstronomy.orbital_period': (
        'has orbital period',
        'does not have orbital period',
    ),
    'StdAstronomy.closer_on_average_than': (
        'is closer to the shared primary on average than',
        'is no closer to the shared primary on average than',
    ),
    'StdAstronomy.shorter_period_than': (
        'has a shorter orbital period than',
        'does not have a shorter orbital period than',
    ),
    'StdMeteorology.agrees_with': ('agrees with', 'does not agree with'),
    'StdMeteorology.differs_from': ('differs from', 'does not differ from'),
    'StdMeteorology.provided_by': ('was provided by', 'was not provided by'),
    'StdMeteorology.observed_at': ('was observed at', 'was not observed at'),
    'StdMeteorology.observed_on': ('was observed at', 'was not observed at'),
    'StdMeteorology.reported_in': ('was reported in', 'was not reported in'),
    'StdMeteorology.normalized_unit': ('is expressed in', 'is not expressed in'),
    'StdMeteorology.source': ('is from', 'is not from'),
    'StdMeteorology.station': ('is for station', 'is not for station'),
    'StdMeteorology.time': ('records the instant', 'does not record the instant'),
    'StdGeology.older_than': ('is older than', 'is not older than'),
    'StdGeology.below': ('is below', 'is not below'),
    'StdGeology.cuts': ('cuts', 'does not cut'),
    'StdGeology.formed_during': ('formed during', 'did not form during'),
    'StdGeology.contains': ('contains', 'does not contain'),
    'StdGeology.contains_element': (
        'contains the element',
        'does not contain the element',
    ),
    'StdGeology.has_thickness': ('has thickness', 'does not have thickness'),
    'StdGeology.within': ('falls within', 'does not fall within'),
    'StdChemistry.containsElement': (
        'contains the element',
        'does not contain the element',
    ),
}


def render(atom):
    if verbs := SCIENCE_VERBS.get(atom[0].removeprefix('¬')):
        return f'{atom[1]} {verbs[atom[0].startswith("¬")]} {atom[2]}'
    if atom[0].removeprefix('¬').startswith('StdBiology.'):
        from .biology import PHRASES, sentence

        predicate = atom[0].removeprefix('¬')
        if predicate.split('.')[-1] in PHRASES:
            return sentence(predicate, atom[1], atom[2], atom[0].startswith('¬'))
    if atom[0].startswith('¬'):
        return '¬' + render(opposite(atom))
    p, x, y = atom
    return f'{x} is a {y}' if p == 'isa' else f'{x} has {p} {y}'


def parse_atom(s, identifier=ID, term=TERM):
    if m := re.fullmatch(rf'({term}) is a ({identifier})', s):
        return ('isa', *m.groups())
    if m := re.fullmatch(rf'({term}) has ({identifier}) ({term})', s):
        x, p, y = m.groups()
        if p != 'isa':
            return (p, x, y)
    raise ValueError(f'invalid atom {s!r} (isa is reserved)')


def conjunction(s):
    return tuple(map(parse_atom, s.split(' and ')))


@dataclass(frozen=True)
class Rule:
    name: str
    body: tuple[Atom, ...]
    head: Atom

    def __str__(self):
        return f'{self.name}: if {" and ".join(map(render, self.body))} then {render(self.head)}'


def parse_rule(s):
    m = re.fullmatch(rf'({ID}): if (.+) then (.+)', s)
    if not m:
        raise ValueError('expected NAME: if CONDITIONS then CONCLUSION')
    name, body, head = m.groups()
    r = Rule(name, conjunction(body), parse_atom(head))
    if variables([r.head]) - variables(r.body):
        raise ValueError('unbound conclusion variable')
    return r


def legacy(source):
    name, facts, rules, commands = None, {}, {}, []
    labels = set()
    for n, raw in enumerate(source.splitlines(), 1):
        line = ' '.join(raw.partition('#')[0].split())
        if not line:
            continue
        try:
            if not line.endswith('.'):
                raise ValueError('missing final period')
            s = line[:-1]
            if name is None:
                if not re.fullmatch(rf'ontology {ID}', s):
                    raise ValueError('expected ontology NAME.')
                name = s.split()[1]
            elif s.startswith(('rule ', 'theorem ')):
                kind, rest = s.split(' ', 1)
                r = parse_rule(rest)
                if r.name in labels:
                    raise ValueError('duplicate label')
                labels.add(r.name)
                if kind == 'rule':
                    rules[r.name] = r
                else:
                    commands.append(('theorem', r))
            elif s.startswith('select '):
                cols, sep, cond = s[7:].partition(' where ')
                cols = tuple(cols.split(', '))
                body = conjunction(cond) if sep else ()
                if (
                    not body
                    or len(set(cols)) != len(cols)
                    or set(cols) - variables(body)
                ):
                    raise ValueError(
                        'expected distinct bound variables and a where clause'
                    )
                commands.append(('select', (cols, body)))
            else:
                goal = s.startswith('prove ')
                a = parse_atom(s[6:] if goal else s)
                if variables([a]):
                    raise ValueError('facts and prove goals must be ground')
                if goal:
                    commands.append(('prove', a))
                else:
                    facts.setdefault(a, f'fact line {n}')
        except ValueError as e:
            raise ValueError(f'line {n}: {e}') from None
    if not name:
        raise ValueError('empty ontology')
    return name, facts, list(rules.values()), commands


def matches(body, index, *, initial=None):
    rows = [(initial or {}, ())]
    for pattern in body:
        out = []
        for env, premises in rows:
            for fact in index.get(pattern[0], ()):
                binding = env.copy()
                for t, value in zip(pattern, fact, strict=False):
                    if (
                        binding.setdefault(t, value) if t.startswith('?') else t
                    ) != value:
                        break
                else:
                    out.append((binding, premises + (fact,)))
        rows = out
    return rows


def close(facts, rules):
    proof = {a: (label, ()) for a, label in facts.items()}
    while True:
        size = len(proof)
        index = {}
        for a in proof:
            index.setdefault(a[0], []).append(a)
        for rule in rules:
            for env, parents in matches(rule.body, index):
                proof.setdefault(substitute(rule.head, env), (rule.name, parents))
        if len(proof) == size:
            for a in proof:
                if a[0].startswith('¬') and opposite(a) in proof:
                    raise ValueError(
                        f'CONTRADICTION — {render(opposite(a))} and {render(a)}'
                    )
            return proof, index


def verify(proof, facts, rules):
    """Replay each step using only previously checked premises."""
    _verify_steps(proof.items(), facts, rules, set())


def _verify_steps(steps, facts, rules, seen):
    by_name = {r.name: r for r in rules}
    for a, (label, parents) in steps:
        if parents:
            r = by_name.get(label)
            if not r or len(parents) != len(r.body) or not seen.issuperset(parents):
                raise ValueError('invalid dependencies')
            env = {}
            for pattern, actual in zip(r.body, parents, strict=False):
                for term, value in zip(pattern, actual, strict=False):
                    if term.startswith('?'):
                        env[term] = value
            if (
                tuple(substitute(p, env) for p in r.body) != parents
                or substitute(r.head, env) != a
            ):
                raise ValueError('invalid rule instance')
        elif a not in facts or facts[a] != label:
            raise ValueError('invalid premise')
        seen.add(a)


def explain(goal, proof):
    needed = {goal}
    for a in reversed(proof):
        if a in needed:
            needed.update(proof[a][1])
    ids = {}
    for a, (label, parents) in proof.items():
        if a in needed:
            ids[a] = str(len(ids) + 1)
            refs = ' from ' + ', '.join(ids[p] for p in parents) if parents else ''
            print(f'  {ids[a]}. {render(a)}  [{label}{refs}]')
