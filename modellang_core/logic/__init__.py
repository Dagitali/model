"""
:mod:`modellang_core.logic` package.

Parse period-terminated statements and apply Horn rules.

Notes
-----
The shared operations include substitution, closure, and proof replay.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Hashable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Literal

# SECTION: CONSTANTS (1 of 2)


ID = r'[A-Za-z_][A-Za-z_0-9]*'
TERM = rf'(?:\??{ID}|0|[1-9][0-9]*)'


# !SECTION


# SECTION: TYPE ALIASES (1 of 2)


Atom = tuple[str, str, str]
Bindings = dict[str, str]
Index = dict[str, list[Atom]]
Step = tuple[str, tuple[Atom, ...]]
Proof = dict[Atom, Step]


# !SECTION


# SECTION: FUNCTIONS (1 of 4)


def variables(
    atoms: Iterable[Atom],
) -> set[str]:
    """
    Collect variable tokens from a sequence of atoms.

    Parameters
    ----------
    atoms : iterable of Atom
        Patterns to inspect.

    Returns
    -------
    set of str
        Distinct tokens starting with a question mark.
    """
    return {t for atom in atoms for t in atom if t.startswith('?')}


def substitute(
    atom: Atom,
    env: Mapping[str, str],
) -> Atom:
    """
    Apply a binding to each token.

    Parameters
    ----------
    atom : Atom
        Predicate, subject, and object tokens.
    env : mapping
        Replacement tokens keyed by variable.

    Returns
    -------
    Atom
        The substituted triple, retaining unbound tokens.
    """
    p, x, y = atom
    return env.get(p, p), env.get(x, x), env.get(y, y)


def opposite(
    atom: Atom,
) -> Atom:
    """
    Toggle explicit negation without changing the arguments.

    Parameters
    ----------
    atom : Atom
        Predicate, subject, and object tokens.

    Returns
    -------
    Atom
        The complementary literal.
    """
    p, x, y = atom
    return (p[1:] if p.startswith('¬') else '¬' + p, x, y)


def verdict(
    proof: Collection[Atom],
    goal: Atom,
) -> str:
    """
    Look for a goal and its explicit opposite.

    Parameters
    ----------
    proof : collection of Atom
        Derived literals.
    goal : Atom
        Ground claim to test.

    Returns
    -------
    str
        PROVED, DISPROVED, or UNKNOWN.
    """
    if goal in proof:
        return 'PROVED'
    return 'DISPROVED' if opposite(goal) in proof else 'UNKNOWN'


def counterexample(
    index: Index,
    rule: Rule,
) -> tuple[Atom, ...] | None:
    """
    Find a grounded violation of a universal claim.

    Parameters
    ----------
    index : Index
        Known ground atoms grouped by predicate.
    rule : Rule
        Universal claim whose premises must hold.

    Returns
    -------
    tuple or None
        Premises and negated conclusion, if witnessed.
    """
    for env, parents in matches(rule.body, index):
        target = substitute(opposite(rule.head), env)
        if target in index.get(target[0], ()):
            return (*parents, target)
    return None


# !SECTION


# SECTION: CONSTANTS (2 of 2)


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


# !SECTION


# SECTION: FUNCTIONS (2 of 4)


def render(
    atom: Atom,
) -> str:
    """
    Describe a literal using its domain vocabulary.

    Parameters
    ----------
    atom : Atom
        Predicate, subject, and object tokens.

    Returns
    -------
    str
        Human-readable statement.
    """
    if verbs := SCIENCE_VERBS.get(atom[0].removeprefix('¬')):
        return f'{atom[1]} {verbs[atom[0].startswith('¬')]} {atom[2]}'
    if atom[0].removeprefix('¬').startswith('StdBiology.'):
        from ..science.biology import PHRASES, sentence

        predicate = atom[0].removeprefix('¬')
        if predicate.split('.')[-1] in PHRASES:
            return sentence(predicate, atom[1], atom[2], atom[0].startswith('¬'))
    if atom[0].startswith('¬'):
        return '¬' + render(opposite(atom))
    p, x, y = atom
    return f'{x} is a {y}' if p == 'isa' else f'{x} has {p} {y}'


def parse_atom(
    s: str,
    identifier: str = ID,
    term: str = TERM,
) -> Atom:
    """
    Parse one legacy classification or property statement.

    Parameters
    ----------
    s : str
        Statement without final period.
    identifier : str
        Pattern for predicate and class names.
    term : str
        Pattern for subject and object tokens.

    Returns
    -------
    Atom
        Normalized triple.

    Raises
    ------
    ValueError
        If the input is malformed or uses a reserved predicate.
    """
    if m := re.fullmatch(rf'({term}) is a ({identifier})', s):
        return ('isa', m[1], m[2])
    if m := re.fullmatch(rf'({term}) has ({identifier}) ({term})', s):
        x, p, y = m.groups()
        if p != 'isa':
            return (p, x, y)
    raise ValueError(f'invalid atom {s!r} (isa is reserved)')


def conjunction(
    s: str,
) -> tuple[Atom, ...]:
    """
    Parse legacy premises separated by and.

    Parameters
    ----------
    s : str
        Conjunction in legacy syntax.

    Returns
    -------
    tuple of Atom
        Premises in source order.

    Raises
    ------
    ValueError
        If a premise is malformed.
    """
    return tuple(map(parse_atom, s.split(' and ')))


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Rule:
    """
    A named implication with ordered premises and one conclusion.

    Attributes
    ----------
    name : str
        Rule identifier used in proof steps.
    body : tuple[Atom, ...]
        Ordered premises of the implication.
    head : Atom
        Conclusion derived from the premises.
    """

    name: str
    body: tuple[Atom, ...]
    head: Atom

    def __str__(
        self: Rule,
    ) -> str:
        """
        Render a rule in legacy notation.

        Returns
        -------
        str
            Named implication without a trailing period.
        """
        premises = ' and '.join(map(render, self.body))
        return f'{self.name}: if {premises} then {render(self.head)}'

    def conclusions(
        self: Rule,
        index: Index,
    ) -> Iterator[tuple[Atom, tuple[Atom, ...]]]:
        """
        Instantiate each conclusion in premise match order.

        Parameters
        ----------
        index : Index
            Available facts grouped by predicate.

        Yields
        ------
        tuple
            Ground conclusion and its ordered supporting facts.
        """
        for bindings, parents in matches(self.body, index):
            yield substitute(self.head, bindings), parents


# !SECTION


# SECTION: TYPE ALIASES (2 of 2)


type Query = tuple[tuple[str, ...], tuple[Atom, ...]]
type ProofRequest = tuple[Literal['prove'], Atom] | tuple[Literal['theorem'], Rule]
type Command = ProofRequest | tuple[Literal['select'], Query]
Program = tuple[str, dict[Atom, str], list[Rule], list[Command]]


# !SECTION


# SECTION: FUNCTIONS (3 of 4)


def parse_rule(
    s: str,
) -> Rule:
    """
    Read an implication and check its conclusion variables.

    Parameters
    ----------
    s : str
        Named legacy rule without its keyword or period.

    Returns
    -------
    Rule
        Parsed implication.

    Raises
    ------
    ValueError
        If syntax is invalid or a head variable is unbound.
    """
    m = re.fullmatch(rf'({ID}): if (.+) then (.+)', s)
    if not m:
        raise ValueError('expected NAME: if CONDITIONS then CONCLUSION')
    name, body, head = m.groups()
    r = Rule(name, conjunction(body), parse_atom(head))
    if variables([r.head]) - variables(r.body):
        raise ValueError('unbound conclusion variable')
    return r


def legacy(
    source: str,
) -> Program:
    """
    Compile a period-terminated ontology.

    Parameters
    ----------
    source : str
        Legacy ontology text.

    Returns
    -------
    Program
        Name, labeled facts, rules, and pending commands.

    Raises
    ------
    ValueError
        If the ontology is empty or a declaration is invalid.
    """
    name = None
    allow_version = False
    facts: dict[Atom, str] = {}
    rules: dict[str, Rule] = {}
    commands: list[Command] = []
    labels = set()
    for n, raw in enumerate(source.splitlines(), 1):
        line = ' '.join(raw.partition('#')[0].split())
        if not line:
            continue
        if allow_version and re.fullmatch(r'version *: *1', line):
            allow_version = False
            continue
        allow_version = False
        try:
            if not line.endswith('.'):
                raise ValueError('missing final period')
            s = line[:-1]
            if name is None:
                if not re.fullmatch(rf'ontology {ID}', s):
                    raise ValueError('expected ontology NAME.')
                name = s.split()[1]
                allow_version = True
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
                projection, sep, cond = s[7:].partition(' where ')
                cols = tuple(projection.split(', '))
                body = conjunction(cond) if sep else ()
                if (
                    not body
                    or len(set(cols)) != len(cols)
                    or set(cols) - variables(body)
                ):
                    raise ValueError(
                        'expected distinct bound variables and a where clause',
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


def matches(
    body: Iterable[Atom],
    index: Index,
    *,
    initial: Bindings | None = None,
) -> list[tuple[Bindings, tuple[Atom, ...]]]:
    """
    Join premise patterns against the fact index.

    Parameters
    ----------
    body : iterable of Atom
        Patterns in join order.
    index : Index
        Known ground atoms grouped by predicate.
    initial : dict, optional
        Bindings already established by the caller.

    Returns
    -------
    list
        Each satisfying binding paired with its supporting facts.
    """
    rows: list[tuple[Bindings, tuple[Atom, ...]]] = [(initial or {}, ())]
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


def predicate_index(
    atoms: Iterable[Atom],
) -> Index:
    """
    Group facts by predicate in their original proof order.

    Parameters
    ----------
    atoms : iterable of Atom
        Ground facts available for matching.

    Returns
    -------
    Index
        Candidate facts for each predicate.
    """
    index: Index = {}
    for atom in atoms:
        index.setdefault(atom[0], []).append(atom)
    return index


def close(
    facts: Mapping[Atom, str],
    rules: Collection[Rule],
) -> tuple[Proof, Index]:
    """
    Derive ground facts until no rule adds a new literal.

    Parameters
    ----------
    facts : mapping
        Ground atoms mapped to their source labels.
    rules : collection of Rule
        Named Horn implications available for derivation.

    Returns
    -------
    tuple
        Proof steps and the final predicate index.

    Raises
    ------
    ValueError
        If both a ground atom and its opposite can be derived.
    """
    proof: Proof = {a: (label, ()) for a, label in facts.items()}
    while True:
        size = len(proof)
        index = predicate_index(proof)
        for rule in rules:
            for result, parents in rule.conclusions(index):
                proof.setdefault(result, (rule.name, parents))
        if len(proof) == size:
            for a in proof:
                if a[0].startswith('¬') and opposite(a) in proof:
                    raise ValueError(
                        f'CONTRADICTION — {render(opposite(a))} and {render(a)}',
                    )
            return proof, index


def verify(
    proof: Proof,
    facts: Mapping[Atom, str],
    rules: Collection[Rule],
) -> None:
    """
    Replay each step using only previously checked premises.

    Parameters
    ----------
    proof : Proof
        Derivation steps in insertion order.
    facts : mapping
        Ground atoms mapped to their source labels.
    rules : collection of Rule
        Named Horn implications available for derivation.

    Raises
    ------
    ValueError
        If a premise, dependency, or rule instance is invalid.
    """
    _verify_steps(proof.items(), facts, rules, set())


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _verify_steps(
    steps: Iterable[tuple[Atom, Step]],
    facts: Mapping[Atom, str],
    rules: Collection[Rule],
    seen: set[Atom],
) -> None:
    """
    Validate an ordered proof fragment.

    Parameters
    ----------
    steps : iterable
        Conclusions and their supporting steps.
    facts : mapping
        Ground atoms mapped to their source labels.
    rules : collection of Rule
        Named Horn implications available for derivation.
    seen : set of Atom
        Verified literals, extended in place.

    Raises
    ------
    ValueError
        If a proof step cannot be replayed.
    """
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


# !SECTION


# SECTION: FUNCTIONS (4 of 4)


def required_steps[T: Hashable](
    goals: Iterable[T],
    reverse_dependencies: Iterable[tuple[T, Iterable[T]]],
) -> set[T]:
    """
    Collect the steps supporting the selected conclusions.

    Parameters
    ----------
    goals : iterable
        Requested atoms or search step identifiers.
    reverse_dependencies : iterable
        Pairs of a step and its premises, with dependents before premises.

    Returns
    -------
    set
        Goals and their transitive prerequisites.
    """
    needed = set(goals)
    for step, parents in reverse_dependencies:
        if step in needed:
            needed.update(parents)
    return needed


def trace(
    proof: Proof,
    goals: Iterable[Atom],
) -> list[Atom]:
    """
    Trace the proof rows supporting a set of conclusions.

    Parameters
    ----------
    proof : dict
        Derived atoms and their supporting evidence.
    goals : iterable
        Conclusions whose supporting facts are needed.

    Returns
    -------
    list
        Relevant atoms in proof order.
    """
    needed = required_steps(
        goals,
        ((atom, parents) for atom, (_, parents) in reversed(proof.items())),
    )
    return [atom for atom in proof if atom in needed]


def explain(
    goal: Atom,
    proof: Proof,
) -> None:
    """
    Print only the derivation steps needed by a goal.

    Parameters
    ----------
    goal : Atom
        Ground claim to test.
    proof : Proof
        Derivation steps in insertion order.
    """
    ids: dict[Atom, str] = {}
    for atom in trace(proof, [goal]):
        label, parents = proof[atom]
        ids[atom] = str(len(ids) + 1)
        refs = ' from ' + ', '.join(ids[p] for p in parents) if parents else ''
        print(f'  {ids[atom]}. {render(atom)}  [{label}{refs}]')


# !SECTION
