"""
:mod:`modellang_core.verification.horn` module.

Construct signed Horn claims and complete explicit or automatic proofs.
"""

from __future__ import annotations

from typing import Any, TypedDict

from ..kernel import dictionary_refs, digest, require
from ..logic.horn import Atom, Program, Rule, close, predicate_index, trace

# SECTION: TYPE ALIASES


# The portable proof format uses a JSON array for each application.
type ProofStep = list[str | list[int] | Atom]


# !SECTION


# SECTION: PROTECTED CLASSES


class _Claim(TypedDict):
    """Pair a Horn goal with its assumptions and replayable derivation."""

    name: str
    given: tuple[Atom, ...]
    goal: Atom
    steps: list[ProofStep]


# !SECTION


# SECTION: FUNCTIONS


def completion(
    rows: list[Atom],
    rules: list[Rule],
    goal: Atom,
) -> list[ProofStep] | None:
    """
    Find the remaining steps needed to derive the requested goal.

    Parameters
    ----------
    rows : sequence
        Records in the order in which they are processed.
    rules : sequence
        Horn clauses available for inference.
    goal : tuple
        Ground conclusion to derive.

    Returns
    -------
    list or None
        Required suffix, or None if the goal is unreachable.
    """
    proof, _ = close(dict.fromkeys(rows, 'given'), rules)
    if goal not in proof:
        return None
    ids = {a: i for i, a in enumerate(rows)}
    tail: list[ProofStep] = []
    for atom in trace(proof, [goal]):
        label, parents = proof[atom]
        if parents:
            ids[atom] = len(rows) + len(tail)
            tail.append([label, [ids[p] for p in parents], atom])
    return tail


def derive(
    facts: dict[Atom, str],
    rules: list[Rule],
    given: tuple[Atom, ...],
    goal: Atom,
    script: list[str] | None,
    namespace: str,
) -> list[ProofStep]:
    """
    Replay a proof script against the available facts and rules.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    given : sequence
        Initial assumptions for the current claim.
    goal : tuple
        Ground atom to establish.
    script : sequence
        Proof steps supplied by the author.
    namespace : str
        Namespace for resolving rule labels.

    Returns
    -------
    list
        Verified rule applications in replay order.

    Raises
    ------
    ValueError
        If the goal cannot be derived from the available facts.
    """
    rows = [*sorted(facts), *given]
    if script is not None:
        ids = {atom: i for i, atom in enumerate(rows)}
        steps: list[ProofStep] = []
        lookup = {r.name: r for r in rules}
        for name in script:
            full = name if '.' in name else namespace + '.' + name
            require(full in lookup, 'unknown proof rule ' + full)
            choices = {
                result: parents
                for result, parents in lookup[full].conclusions(predicate_index(ids))
                if result not in ids
            }
            require(len(choices) == 1, 'apply requires one new conclusion for ' + full)
            result, parents = choices.popitem()
            ids[result] = len(rows) + len(steps)
            steps.append([full, [ids[p] for p in parents], result])
        require(
            goal in ids and (not steps or steps[-1][2] == goal),
            'qed does not establish the requested goal',
        )
    else:
        tail = completion(rows, rules, goal)
        if tail is None:
            raise ValueError('goal outside Horn closure: ' + ' '.join(goal))
        return tail
    return steps


def horn_payload(
    program: Program,
    lock: dict[str, Any],
) -> dict[str, Any]:
    """
    Assemble the Horn obligations and source digest for replay.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    lock : dict
        Source manifest for this program.

    Returns
    -------
    dict
        Ground facts, rules, claims, and source lock.
    """
    _, facts, rules, commands = program
    require(
        not getattr(facts, 'schema', {}).get('formulas')
        and not getattr(facts, 'schema', {}).get('induction'),
        'this construction path supports signed Horn goals only; use prove for formulas',
    )
    claims: list[_Claim] = []
    for cmd in commands:
        if cmd[0] == 'select':
            continue
        if cmd[0] == 'theorem':
            rule = cmd[1]
            name, given, goal = rule.name, rule.body, rule.head
        else:
            name, given, goal = f'goal_{len(claims) + 1}', (), cmd[1]
        claims.append(_Claim(name=name, given=given, goal=goal, steps=[]))
    require(claims, 'no proof obligations')
    payload: dict[str, Any] = dict(
        lock=digest(lock),
        facts=sorted(facts),
        rules={r.name: [r.body, r.head] for r in rules},
        claims=claims,
    )
    namespaces = {
        ns
        for ns, module in lock['modules'].items()
        if module.get('package', {}).get('kind') == 'dictionary'
    }
    if namespaces:
        payload['provenance'] = {
            'manifest': lock,
            'facts': [
                dict(
                    premise=facts[atom],
                    dictionaries=dictionary_refs([list(atom)], namespaces),
                )
                for atom in sorted(facts)
            ],
            'rules': {
                rule.name: dictionary_refs(
                    [list(a) for a in (*rule.body, rule.head)],
                    namespaces,
                )
                for rule in rules
            },
        }
    return payload


# !SECTION
