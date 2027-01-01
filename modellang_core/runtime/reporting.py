"""
:mod:`modellang_core.runtime.reporting` module.

Write program summaries, ordered query rows, and proof evidence.
"""

from __future__ import annotations

import json
from typing import Any

from ..language.validation import Prepared
from ..logic.horn import Atom, Proof, Query, trace
from ..presentation.rendering import render
from ..presentation.search import format_search

# SECTION: FUNCTIONS


def derivation(
    status: str,
    title: str,
    proof: Proof,
    literals: tuple[Atom, ...],
) -> None:
    """
    Show a Horn verdict and its supporting derivations in order.

    Parameters
    ----------
    status : str
        Ground or universal verdict.
    title : str
        Rendered claim.
    proof : Proof
        Closure containing the support.
    literals : tuple of Atom
        Goal or counterexample premises, empty for an unknown result.
    """
    print(status, title)
    for literal in literals:
        explain(literal, proof)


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


def heading(
    query: Query,
) -> None:
    """
    Print a selection label and column names before projection.

    Parameters
    ----------
    query : Query
        Bound selection with an optional label.
    """
    label = getattr(query, 'label', None)
    if label is not None:
        print(label)
    print(' | '.join(query[0]))


def report(
    prepared: Prepared,
    *,
    check_only: bool = False,
    prove_only: bool = False,
) -> bool:
    """
    Print the program summary, domain results, and completed obligations.

    Parameters
    ----------
    prepared : Prepared
        Request-local program and proof state.
    check_only : bool, optional
        Print the validation summary without executing commands.
    prove_only : bool, optional
        Require proof obligations and omit queries.

    Returns
    -------
    bool
        Whether the reported domain obligations succeeded.

    Raises
    ------
    ValueError
        If proof mode has no obligations or execution fails.
    """
    name, facts, rules, commands = prepared.program
    base, prover = prepared.proof, prepared.prover
    print(
        f'{name} | {len(facts)} facts, {len(rules)} rules, '
        f'{len(base) - len(facts)} inferred',
    )
    schema = getattr(facts, 'schema', {})
    if prover:
        label = 'Logic' if 'propositions' in schema else 'First-order logic'
        print(f'{label} | {len(schema['formulas'])} named formulas')
    for label, reading in getattr(facts, 'weather', {}).items():
        print(f'{label} — {reading.describe()}')
    for label, category in getattr(facts, 'categories', {}).items():
        print(f'{label} — {category.summary()}')
    for label, run in getattr(facts, 'search_runs', {}).items():
        print(f'{label} — {run.summary()}')
    for label, reading in getattr(facts, 'astronomy', {}).items():
        print(f'{label} — {reading}')
    for label, result in getattr(facts, 'geology_results', {}).items():
        print(f'{label} {result}')
    for label, result in getattr(facts, 'chemistry_results', {}).items():
        print(f'{label} · {result}')
    for label, result in getattr(facts, 'physics_results', {}).items():
        print(f'MATCH {label} · {result}')
    if check_only:
        if prover:
            for message in prover.class_conflicts():
                print(message)
        print('VALID')
        return True
    scoped = getattr(getattr(facts, 'module', None), 'context_results', []) + getattr(
        facts,
        'temporal_results',
        [],
    )
    modal_results = getattr(facts, 'modal_results', [])
    namespace = schema.get('namespace')
    prob = schema.get('probability', {}).get(namespace, {})
    fuzzy = schema.get('fuzzy', {}).get(namespace, {})
    obligations = prob.get('proofs', []) + fuzzy.get('proofs', [])
    induction = schema.get('induction', {}).get(namespace, {}).get('proofs', [])
    analogy = schema.get('analogy')
    if prove_only:
        has_proofs = any(cmd[0] != 'select' for cmd in commands)
        goals = prover.goals if prover else ()
        if not any(
            (has_proofs, analogy, induction, obligations, modal_results, scoped, goals),
        ):
            raise ValueError('no proof obligations in entry file')
    else:
        for label, value in schema.get('evaluate', []):
            print(f'{label} = {value}')
        for domain in (prob, fuzzy):
            for key, item in domain.get('evaluations', {}).items():
                print(f'{key} = {item['value']} [{item['method']}]')
        for key, item in prob.get('bayesian', {}).items():
            print(f'{key} / {item['hypothesis']} = {item['value']} [exact Bayes]')
            for step in item['steps']:
                print(
                    f'  {step['evidence']}: {step['prior']} × '
                    f'{step['likelihood']} = {step['joint']}',
                )
                print(
                    f'  evidence mass: {step['joint']} + '
                    f'{step['other_joint']} = {step['normalizer']}',
                )
                print(
                    f'  posterior: ({step['joint']}) / ('
                    f'{step['normalizer']}) = {step['posterior']}',
                )
    ok = True
    if analogy:
        from ..presentation.analogy import display_analogy

        display_analogy(analogy)
        ok = analogy['status'] == 'VERIFIED'
    for item in induction:
        print(f'{item['status']} {item['name']} [{item['method']}] {item['statement']}')
        for case in item['cases']:
            print(f'  {case['case']} [{case['status']}] {case['detail']}')
        if 'counterexample' in item:
            print('  Counterexample', json.dumps(item['counterexample']))
        ok = ok and item['status'] == 'PROVED'
    for item in obligations:
        print(f'{item['status']} goal {item['expression']} [{item['method']}]')
        print('  support: ' + json.dumps(item['trace'], ensure_ascii=False))
        ok = ok and item['status'] == 'PROVED'
    for status, goal, details in scoped:
        if status == 'INCONCLUSIVE':
            print(f'{status} goal {goal} ({details[0]})')
        else:
            print(f'{status} goal {goal}')
            if details:
                print('  support: ' + ', '.join(details))
        ok = ok and status == 'PROVED'
    for item in modal_results:
        print(
            f'{item['status']} {item.get('kind', 'goal')} {item['world']} / '
            f'{item['formula']}',
        )
        if item.get('support'):
            print('  support: ' + ', '.join(item['support']))
        for step in item.get('alternatives', []):
            print(
                f'  {step['world']} / {step['agent']} {step['operator']} → '
                f'{', '.join(step['worlds'])}',
            )
        if 'countermodel' in item:
            print(
                '  countermodel: '
                + json.dumps(item['countermodel'], ensure_ascii=False),
            )
        if 'reason' in item:
            print('  ' + item['reason'])
        ok = ok and item['status'] == 'PROVED'
    return ok


def rows(
    values: list[tuple[str, ...]],
) -> None:
    """
    Print projected rows and their count.

    Parameters
    ----------
    values : list of tuple
        Distinct rows in projection order.
    """
    for row in values:
        print(' | '.join(row))
    print(f'({len(values)} rows)')


def search(
    result: dict[str, Any],
) -> None:
    """
    Print automatic proof search evidence.

    Parameters
    ----------
    result : dict
        Search outcome with replayable evidence when available.
    """
    print(format_search(result))


def verdict(
    status: str,
    kind: str,
    label: str,
    detail: str,
) -> None:
    """
    Print a solver verdict without changing the underlying proof state.

    Parameters
    ----------
    status : str
        Verdict using the requested claim convention.
    kind : str
        Goal, theorem, or lemma.
    label : str
        Display name of the claim.
    detail : str
        Support, countermodel, or reason for uncertainty.
    """
    if status in ('PROVED', 'REFUTED', 'DISPROVED'):
        print(f'{status} {kind} {label}\n  support: {detail}')
    elif status == 'INCONCLUSIVE':
        print(f'INCONCLUSIVE {kind} {label} ({detail})')
    else:
        print(f'UNKNOWN {kind} {label}')
        if detail.startswith('Countermodel:'):
            print('  ' + detail)


# !SECTION
