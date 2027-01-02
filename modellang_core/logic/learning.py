"""
:mod:`modellang_core.logic.learning` module.

Find sufficient, reviewable changes to a signed Horn theory.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Self

from ..kernel import require
from ..language.serialization import compact
from ..language.source import atom
from .horn import (
    Atom,
    Command,
    Index,
    Program,
    Proof,
    Rule,
    close,
    matches,
    substitute,
    variables,
)

# SECTION: CONSTANTS


MARKER = re.compile(r'^\s*(.+?)\s+# MODEL assumption (\d+)\s*$')


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Proposal:
    """
    Describe a possible change to a theory for the user to review.

    Attributes
    ----------
    reason : str
        Explanation of the proposed change.
    body : tuple
        Ordered premises of the implication.
    head : tuple
        Conclusion derived from the premises.
    """

    reason: str
    body: tuple
    head: tuple

    # SECTION: Properties

    @property
    def statement(self: Self) -> str:
        """
        Format the proposed fact or conditional rule.

        Returns
        -------
        str
            Proposed statement without an assumption marker.
        """
        condition = ' ∧ '.join(map(compact, self.body))
        return (condition + ' ⇒ ' if condition else '') + compact(self.head)

    # !SECTION

    # SECTION: Instance Methods

    def fragment(
        self: Self,
        source: str,
    ) -> str:
        """
        Insert a numbered assumption into an editable source fragment.

        Parameters
        ----------
        source : str
            Source text to interpret.

        Returns
        -------
        str
            Editable source with a numbered marker.
        """
        n = 1
        while (
            f'assumption_{n}' in source
            or f'# MODEL assumption {n}' in source
            or f'# MODEL retracted {n}' in source
        ):
            n += 1
        prefix = f'rules:\n  assumption_{n}: ' if self.body else 'facts:\n  - '
        return f'{prefix}{self.statement}  # MODEL assumption {n}'

    # !SECTION


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _trial(
    program: Program,
    request: Command,
) -> tuple[Atom, tuple[Atom, ...], Proof, Index]:
    """
    Derive consequences under the question's temporary premises.

    Parameters
    ----------
    program : Program
        Active theory.
    request : Command
        Ground question or theorem to investigate.

    Returns
    -------
    tuple
        Goal, temporary premises, closure, and predicate index.

    Raises
    ------
    ValueError
        If the request is a projection or the trial is inconsistent.
    """
    if request[0] == 'select':
        raise ValueError('expected a proof request')
    if request[0] == 'theorem':
        goal, given = request[1].head, request[1].body
    else:
        goal, given = request[1], ()
    _, facts, rules, _ = program
    return goal, given, *close(facts | dict.fromkeys(given, 'assumption'), rules)


# !SECTION


# SECTION: FUNCTIONS


def assumptions(
    text: str,
) -> Iterator[tuple[int, str, str]]:
    """
    Enumerate approved premises with their editable source labels.

    Parameters
    ----------
    text : str
        Editable source containing numbered assumptions.

    Yields
    ------
    tuple
        One-based source line, assumption number, and statement.
    """
    for line, number, statement, _ in labeled_assumptions(text, ''):
        yield line, number, statement


def diagnose(
    program: Program,
    request: Command,
) -> str:
    """
    Explain why the current premises do not establish the goal.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    request : object
        Operation and arguments to process.

    Returns
    -------
    str
        Reason the goal remains unresolved.
    """
    goal, _, known, _ = _trial(program, request)
    for rule in program[2]:
        binding = matches((rule.head,), {goal[0]: [goal]})
        if not binding:
            continue
        env = binding[0][0]
        missing_terms = [
            compact(term)
            for atom in rule.body
            if (term := substitute(atom, env)) not in known
        ]
        if missing_terms:
            return f'Rule {rule.name} has unresolved conditions · ' + ' ∧ '.join(
                missing_terms,
            )
    return 'No matching rule concludes ' + compact(goal) + '.'


def labeled_assumptions(
    text: str,
    namespace: str,
) -> Iterator[tuple[int, str, str, str]]:
    """
    Match each marked premise to its Horn proof label.

    Parameters
    ----------
    text : str
        Source containing assumption markers.
    namespace : str
        Owning module name, or an empty string for unqualified proofs.

    Yields
    ------
    tuple
        Source line, assumption number, statement, and proof label.
        Facts use their line number and rules use their declared name.
    """
    for i, line in enumerate(text.splitlines(), 1):
        if m := MARKER.fullmatch(line):
            entry = m[1]
            if entry.startswith('- '):
                yield i, m[2], entry[2:], f'{namespace} fact line {i}'.strip()
            elif entry.startswith(f'assumption_{m[2]}:'):
                name, _, statement = entry.partition(':')
                label = f'{namespace}.{name}' if namespace else name
                yield i, m[2], statement.strip(), label


def missing(
    goal: Atom,
    rules: list[Rule],
    known: Proof,
    index: Index,
) -> Iterator[tuple[str, Atom]]:
    """
    Follow rule heads backward to find a single missing premise.

    Parameters
    ----------
    goal : tuple
        Ground conclusion to derive.
    rules : sequence
        Horn clauses available for inference.
    known : object
        Previously established facts or names.
    index : object
        Lookup structure for derived facts.

    Yields
    ------
    tuple
        Rule name and unresolved premise.
    """
    queue = deque([goal])
    seen = {goal}
    while queue and len(seen) <= 64:
        target = queue.popleft()
        for r in rules:
            binding = matches((r.head,), {target[0]: [target]})
            if not binding:
                continue
            for i, premise in enumerate(r.body):
                other = r.body[:i] + r.body[i + 1 :]
                for env, _ in matches(other, index, initial=binding[0][0]):
                    if not variables([premise]) <= env.keys():
                        continue
                    need = substitute(premise, env)
                    if need in known or need in seen:
                        continue
                    seen.add(need)
                    yield r.name, need
                    if len(seen) >= 64:
                        return
                    queue.append(need)


def propose(
    program: Program,
    request: Command,
    custom: str | None = None,
) -> Iterator[Proposal]:
    """
    Generate candidate premises for review before applying them.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    request : object
        Operation and arguments to process.
    custom : object, optional
        Proposed premise supplied by the user.

    Yields
    ------
    Proposal
        Possible change awaiting approval.
    """
    _, facts, rules, _ = program
    schema = getattr(facts, 'schema', {})
    require(supported(facts), 'Learning requires a standalone signed Horn ontology.')
    goal, given, known, index = _trial(program, request)
    require(goal not in known, 'The goal already follows.')
    prefix = schema.get('namespace', '')

    def local(
        atom: Atom,
    ) -> Atom:
        """
        Remove local namespace prefixes from an atom.

        Parameters
        ----------
        atom : tuple
            Predicate and its two arguments.

        Returns
        -------
        tuple
            Atom expressed in local names.
        """
        if not prefix:
            return atom
        predicate, subject, value = atom
        namespace = prefix + '.'
        return (
            predicate.replace('¬' + namespace, '¬').removeprefix(namespace),
            subject.removeprefix(namespace),
            value.removeprefix(namespace),
        )

    if custom is not None:
        sides = custom.split('⇒')
        require(len(sides) <= 2, 'Use one fact or one Horn rule.')
        head = atom(sides[-1])
        body = (
            tuple(atom(term) for term in sides[0].split('∧')) if len(sides) == 2 else ()
        )
        require(
            not variables([head]) - variables(body),
            'Unbound variable in conclusion.',
        )
        if not body:
            require(
                head != local(goal),
                'Provide evidence other than the requested fact.',
            )
        elif given:
            # Reject direct restatements even when a variable has been renamed.
            renamed = {v: '?x' for v in variables(body)}
            target = local(goal)
            require(
                not (
                    substitute(head, renamed) == target
                    and {substitute(x, renamed) for x in body} == set(map(local, given))
                ),
                'Provide a rule other than the requested implication.',
            )
        yield Proposal('Your proposed premise. Should MODEL assume it?', body, head)
        return
    found = False
    for label, need in missing(goal, rules, known, index):
        body = given if variables([need]) else ()
        found = True
        yield Proposal(
            f'Rule {label} needs {compact(local(need))}.',
            tuple(map(local, body)),
            local(need),
        )
    if found:
        return

    # A bridge is only a hypothesis. Avoid restating a universal goal.
    _, subject, value = goal
    if not any(matches((r.head,), {goal[0]: [goal]}) for r in rules):
        candidates = [a for a in known if a[1] == subject and a not in given]
        if not candidates or len(candidates) > 16:
            return
        # Drop a consequence if the other conditions already imply it.
        for a in list(candidates):
            others = [x for x in candidates if x != a]
            if others and a in close(dict.fromkeys(others, 'assumption'), rules)[0]:
                candidates.remove(a)

        def generic(
            atom: Atom,
        ) -> Atom:
            """
            Replace matching arguments with a shared variable.

            Parameters
            ----------
            atom : tuple
                Predicate and its two arguments.

            Returns
            -------
            tuple
                Atom with matching terms generalized.
            """
            p, x, y = local(atom)
            return (
                p,
                '?x',
                (
                    '?x'
                    if atom[0].removeprefix('¬') != 'isa' and atom[2] == subject
                    else y
                ),
            )

        body = tuple(map(generic, candidates))
        head = generic(goal)
        if head in body or (given and body == tuple(map(local, given))):
            return
        label = value if goal[0].removeprefix('¬') == 'isa' else goal[0]
        yield Proposal(
            f'No rule concludes {label} here. Should these conditions suffice for every matching object?',
            body,
            head,
        )


def support(
    facts: Mapping[Atom, str],
    payload: dict[str, Any],
) -> Iterator[str]:
    """
    Identify only the assumptions used in the replayed proof.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    payload : dict
        Structured request or proof data.

    Yields
    ------
    str
        Label of a premise used by the proof.
    """
    if len(payload['claims']) > 1:
        yield from dict.fromkeys(
            label
            for claim in payload['claims']
            for label in support(facts, dict(payload, claims=[claim]))
        )
        return
    claim = payload['claims'][0]
    steps = claim['steps']
    used = {j for _, refs, _ in steps for j in refs}
    if not steps and claim['goal'] in payload['facts']:
        used.add(payload['facts'].index(claim['goal']))
    labels = {facts[tuple(a)] for j, a in enumerate(payload['facts']) if j in used}
    prefix = getattr(facts, 'schema', {}).get('namespace', '')
    labels.update(name for name, _, _ in steps)
    source = getattr(facts, 'original', '')
    for _, n, entry, label in labeled_assumptions(source, prefix):
        if label in labels:
            yield f'ASSUMPTION {n} · {entry}'


def supported(
    facts: Mapping[Atom, str],
) -> bool:
    """
    Determine whether the theory supports premise suggestions.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.

    Returns
    -------
    bool
        Whether the proposal engine supports this program.
    """
    schema = getattr(facts, 'schema', {})
    return (
        not schema.get('formulas')
        and not schema.get('induction')
        and len(schema.get('namespaces', [])) <= 1
    )


# !SECTION
