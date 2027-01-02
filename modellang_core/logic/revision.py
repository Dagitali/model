"""
:mod:`modellang_core.logic.revision` module.

Recompute finite Horn consequences and compare independent proof snapshots.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from ..kernel import require
from ..language.serialization import compact
from ..language.source import tree
from .horn import Atom, Program, Proof, close, counterexample, verdict
from .learning import assumptions, labeled_assumptions

# SECTION: DATA CLASSES


@dataclass
class Snapshot:
    """
    Capture the ground consequences and verdicts of a theory revision.

    Attributes
    ----------
    program : tuple
        Parsed ontology, facts, rules, and commands.
    ground : dict
        Ground consequences indexed by atom.
    claims : dict
        Proof outcomes indexed by claim.
    """

    program: Program
    ground: Proof
    claims: dict[str, str]

    # SECTION: Class Methods

    @classmethod
    def build(
        cls: type[Self],
        program: Program,
    ) -> Snapshot:
        """
        Capture the current facts and claim outcomes for comparison.

        Parameters
        ----------
        program : Program
            Parsed ontology, facts, rules, and commands.

        Returns
        -------
        Snapshot
            Independent view of the current consequences.
        """
        _, facts, rules, commands = program
        ground, index = close(facts, rules)
        claims = {}
        for cmd in commands:
            if cmd[0] == 'theorem':
                arg = cmd[1]
                proof, _ = close(facts | dict.fromkeys(arg.body, 'assumption'), rules)
                claims[arg.name] = (
                    'PROVED'
                    if arg.head in proof
                    else 'DISPROVED'
                    if counterexample(index, arg)
                    else 'UNKNOWN'
                )
            elif cmd[0] == 'prove':
                claims[compact(cmd[1])] = verdict(ground, cmd[1])
        schema = getattr(facts, 'schema', {})
        if 'formulas' in schema and (
            claims or any(k in ('lemma', 'theorem') for k, _, _ in schema['formulas'])
        ):
            from .proofs.search import run_search

            claims = {
                r['name']: ('DISPROVED' if r['status'] == 'REFUTED' else r['status'])
                for r in run_search(program)
            }
        return cls(program, ground, claims)

    # !SECTION

    # SECTION: Instance Methods

    def report(
        self: Self,
        after: Snapshot,
        number: str | None = None,
    ) -> list[str]:
        """
        Report changes in support and verdicts after a retraction.

        Parameters
        ----------
        after : Snapshot
            Theory state after the proposed change.
        number : str, optional
            Identifier of the assumption to inspect.

        Returns
        -------
        list
            Differences between the two snapshots.
        """
        rows = []
        if number:
            touched = affected(self.program, number)
            for atom in sorted(touched & after.ground.keys()):
                rows.append(
                    'STILL PROVED · ' + compact(atom) + ' · ' + after.ground[atom][0],
                )
        for atom in sorted(self.ground.keys() - after.ground.keys()):
            rows.append('NO LONGER DERIVED · ' + compact(atom))
        for atom in sorted(after.ground.keys() - self.ground.keys()):
            rows.append('ADDED · ' + compact(atom))
        for label in sorted(self.claims.keys() | after.claims.keys()):
            old = self.claims.get(label, 'NEW')
            new = after.claims.get(label, 'REMOVED')
            if old != new or number:
                rows.append(f'{old} → {new} · {label}')
        return rows

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


def affected(
    program: Program,
    number: str,
) -> set[Atom]:
    """
    Trace ground consequences reachable from the selected assumption.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    number : str
        Identifier of the assumption to inspect.

    Returns
    -------
    set
        Atoms affected by the assumption.
    """
    _, facts, rules, _ = program
    prefix = getattr(facts, 'schema', {}).get('namespace', '')
    source = getattr(facts, 'original', '')
    label = next(
        key for _, n, _, key in labeled_assumptions(source, prefix) if n == number
    )
    touched = {atom for atom, origin in facts.items() if origin == label}
    _, index = close(facts, rules)
    edges: defaultdict[Atom, set[Atom]] = defaultdict(set)
    for rule in rules:
        for result, parents in rule.conclusions(index):
            if rule.name == label:
                touched.add(result)
            for parent in parents:
                edges[parent].add(result)
    pending = list(touched)
    while pending:
        for child in edges.get(pending.pop(), ()):
            if child not in touched:
                touched.add(child)
                pending.append(child)
    return touched


def conflict_report(
    text: str,
    path: Path | None,
    error: ValueError,
    active: str,
) -> str:
    """
    Explain which individual retractions would resolve the conflict.

    Parameters
    ----------
    text : str
        Source text to interpret.
    path : Path
        Location of the source or artifact.
    error : Exception
        Failure encountered while applying the edit.
    active : object
        Current set of accepted premises.

    Returns
    -------
    str
        Explanation of candidate retractions.
    """
    from ..language.validation import checked

    lines = ['Rejected edit · ' + str(error)]
    current = {(n, body) for _, n, body in assumptions(active)}
    for _, number, body in assumptions(text):
        if (number, body) not in current:
            continue
        try:
            Snapshot.build(checked(without(active, number), path))
            Snapshot.build(checked(without(text, number), path))
        except (ValueError, OSError, RecursionError):
            continue
        lines.append(
            f'Removing assumption {number} would allow this edit. Preview with :impact {number}.',
        )
    return '\n'.join(lines)


def without(
    source: str,
    number: str,
) -> str:
    """
    Remove a marked premise while reserving its assumption number.

    Parameters
    ----------
    source : str
        Source text to interpret.
    number : str
        Identifier of the assumption to inspect.

    Returns
    -------
    str
        Source with the selected premise removed.

    Raises
    ------
    ValueError
        If the number does not identify a marked premise.
    """
    rows = source.splitlines(keepends=True)
    hits = [i for i, n, _ in assumptions(source) if n == number]
    require(
        len(hits) == 1,
        'Expected one approved premise. Use :assumptions for the current numbers.',
    )
    line = hits[0]
    for section in tree(source).children:
        if section.text not in ('rules:', 'facts:'):
            continue
        for node in section.children:
            if node.line != line:
                continue
            require(
                not node.children,
                'Only single-line approved premises can be retracted.',
            )
            if len(section.children) == 1:
                rows[section.line - 1] = ''
            rows[line - 1] = f'# MODEL retracted {number}\n'
            return ''.join(rows)
    raise ValueError('Expected a marked premise in facts or rules.')


# !SECTION
