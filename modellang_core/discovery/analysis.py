"""
:mod:`modellang_core.discovery.analysis` module.

Analyze source or a validated closure with the same discovery plan.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..language.records import Facts
from ..math.sequences import patterns
from .observations import summarize
from .verification import check_goal

if TYPE_CHECKING:
    from ..logic.horn import Proof, Rule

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
    from ..language.syntax import parse
    from ..language.validation import validated_closure

    _, facts, rules, _ = parse(source, path)
    if not isinstance(facts, Facts) or not hasattr(facts, 'schema'):
        raise ValueError('discovery requires a typed ontology')
    base, _ = validated_closure(facts, rules)
    if not prove and not question:
        from ..logic.proofs.prover import Prover

        Prover(facts, rules).consistent()
    return discover(facts, rules, base, prove or bool(question), question)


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
        from ..logic.proofs.prover import Prover

        prover = Prover(facts, rules)
        prover.consistent()
    for goal in plan['goals']:
        if selected and not (goal.get('classes') and set(goal['classes']) <= selected):
            continue
        row = goal.copy()
        tree = row.pop('tree')
        summarize(row, base, scope)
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


# !SECTION
