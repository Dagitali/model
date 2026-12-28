"""
:mod:`modellang_core.execution` module.

Execute validated program commands for terminal and editor requests.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .conversation import temporary
from .kernel import require
from .logic.horn import (
    Atom,
    Command,
    Index,
    Proof,
    Rule,
    close,
    counterexample,
    explain,
    matches,
    opposite,
    render,
    substitute,
    variables,
    verify,
)
from .source_syntax import tree
from .validation import Prepared, prepare

if TYPE_CHECKING:
    import z3  # type: ignore[import-untyped]

    from .logic.prover import Prover

# SECTION: FUNCTIONS


def merge(
    source: str,
    fragment: str,
) -> str:
    """
    Merge new statements into native sections while retaining indentation.

    Parameters
    ----------
    source : str
        Source text to interpret.
    fragment : str
        New declarations to merge into the source.

    Returns
    -------
    str
        Updated ontology text with existing indentation preserved.
    """
    entries = list(tree(fragment).mapping())
    require(entries, 'empty edit')
    rows = source.splitlines()
    lines = fragment.splitlines()
    for i, (key, value, node) in enumerate(entries):
        require(
            not value and key not in ('ontology', 'version', 'namespace'),
            'use :replace for headers',
        )
        end = entries[i + 1][2].line - 1 if i + 1 < len(entries) else len(lines)
        body = lines[node.line : end]
        match = next(
            (
                j
                for j, line in enumerate(rows)
                if line.split('#')[0].strip() == key + ':' and not line.startswith(' ')
            ),
            None,
        )
        if match is None:
            rows.extend([key + ':', *body])
        else:
            pos = next(
                (
                    j
                    for j in range(match + 1, len(rows))
                    if rows[j].strip() and not rows[j].startswith((' ', '#'))
                ),
                len(rows),
            )
            rows[pos:pos] = body
    return '\n'.join(rows) + '\n'


def bind(
    source: str,
    kind: str,
    arg: str,
    path: Path | None,
) -> tuple[Prepared, Command]:
    """
    Bind a temporary question against a validated program.

    Parameters
    ----------
    source : str
        Current ontology contents.
    kind : str
        Question operation such as prove or select.
    arg : str
        Expression to bind.
    path : Path, optional
        Base location for resolving imports.

    Returns
    -------
    tuple
        Prepared state and its bound command.

    Raises
    ------
    ValueError
        If the temporary request cannot be resolved.
    """
    text = merge(source, temporary(source, kind, arg))
    prepared = prepare(text, path)
    commands = prepared.program[3]
    lookup = 'select' if kind == 'theorem' else kind
    items = [c for c in commands if c[0] == lookup]
    require(items, 'unsupported temporary request')
    request = items[-1]
    if kind == 'theorem' and request[0] == 'select':
        # Resolve both predicates using the loaded ontology's query binder.
        # No result rows are consulted for the universal claim.
        _, (premise, goal) = request[1]
        request = ('theorem', Rule('repl_universal', (premise,), goal))
    return prepared, request


def project(
    columns: tuple[str, ...],
    body: tuple[Atom, ...],
    index: Index,
    prover: Prover | None,
) -> list[tuple[str, ...]]:
    """
    Project unique bindings from the verified request in stable order.

    Parameters
    ----------
    columns : tuple of str
        Projection variables in requested order.
    body : tuple of Atom
        Bound conditions to match.
    index : Index
        Verified Horn index for the request.
    prover : Prover or None
        Formula solver when the ontology requires one.

    Returns
    -------
    list of tuple
        Distinct rows sorted by MODEL tokens.
    """
    rows = (
        prover.query(columns, body)
        if prover
        else {tuple(env[c] for c in columns) for env, _ in matches(body, index)}
    )
    return sorted(rows)


def run(
    source: str,
    path: Path | None = None,
    check_only: bool = False,
    *,
    prove_only: bool = False,
) -> bool:
    """
    Validate an ontology and print the requested results.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.
    check_only : bool, optional
        Stop after checking consistency.
    prove_only : bool, optional
        Require proof obligations and suppress unrelated output.

    Returns
    -------
    bool
        Whether the requested checks and proof obligations succeeded.

    Raises
    ------
    ValueError
        If validation or execution fails.
    """
    return report(prepare(source, path), check_only=check_only, prove_only=prove_only)


def display_search(
    row: dict[str, Any],
) -> None:
    """
    Print the search status and supporting steps.

    Parameters
    ----------
    row : dict
        Outcome and steps for one search goal.
    """
    print(f'{row['status']} {row['kind']} {row['name']}')
    checks = row['checks']
    unit = 'check' if checks == 1 else 'checks'
    print(
        f'  Search — {row['method']}, {checks} solver {unit}, '
        f'{len(row['selected'])} of {row['available']} premises used',
    )
    if row['reason']:
        print('  ' + row['reason'])

    def readable(
        text: str,
    ) -> str:
        """
        Rewrite solver syntax for readable proof output.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        str
            Readable form of the solver expression.
        """
        for prefix in ('class:', 'predicate:', 'individual:'):
            text = text.replace(prefix, '')
        return text

    previous: list[str] = []
    for step in row['steps']:
        if step.get('assumptions') and step['assumptions'] != previous:
            print('  Assume ' + readable(', '.join(step['assumptions'])))
        previous = step.get('assumptions', [])
        print(
            '  '
            + (step['id'] + ' ' if 'id' in step else '')
            + step['role']
            + ' — '
            + readable(step['claim']),
        )
        print('    Using ' + (', '.join(step['using']) or 'logic and arithmetic'))


def prove(
    prover: Prover,
    kind: str,
    label: str,
    expr: z3.BoolRef,
) -> bool:
    """
    Report the proof outcome and indicate whether the claim holds.

    Parameters
    ----------
    prover : Prover
        Solver and proof plans for this program.
    kind : str
        Category of declaration or operation.
    label : str
        Name used to identify the statement in reports.
    expr : z3.BoolRef
        Solver expression for the current obligation.

    Returns
    -------
    bool
        Whether the solver established the claim.
    """
    plan = prover.plans.get(label)
    if plan == 'automatic':
        from .logic.search import solve

        report = solve(prover, kind, label, expr)
        display_search(report)
        if report['status'] != 'PROVED':
            return False
        if kind in ('lemma', 'theorem'):
            prover.add(kind + ' ' + label, expr)
        return True
    if plan is not None:
        from .logic import strategies

        return strategies.verify(prover, kind, label, expr, plan)
    status, detail = prover.verdict(expr)
    if status in ('PROVED', 'REFUTED'):
        if status == 'REFUTED' and kind == 'goal':
            status = 'DISPROVED'
        print(f'{status} {kind} {label}\n  support: {detail}')
        if status == 'PROVED' and kind == 'lemma':
            prover.add('lemma ' + label, expr)
    elif status == 'INCONCLUSIVE':
        print(f'INCONCLUSIVE {kind} {label} ({detail})')
    else:
        print(f'UNKNOWN {kind} {label}')
    return status == 'PROVED'


def report(
    prepared: Prepared,
    *,
    check_only: bool = False,
    prove_only: bool = False,
) -> bool:
    """
    Execute the requested commands using an already validated program.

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
        Whether all requested operations succeeded.

    Raises
    ------
    ValueError
        If proof mode has no obligations or execution fails.
    """
    name, facts, rules, commands = prepared.program
    base, index, prover = prepared.proof, prepared.index, prepared.prover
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
        commands = [cmd for cmd in commands if cmd[0] != 'select']
        goals = prover.goals if prover else ()
        if not any(
            (commands, analogy, induction, obligations, modal_results, scoped, goals),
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
        from .analogy import display

        display(analogy)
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
    if prover:
        for goal in prover.goals:
            ok = prove(prover, *goal) and ok
    return execute_commands(facts, rules, commands, base, index, prover) and ok


def execute_commands(
    facts: dict[Atom, str],
    rules: list[Rule],
    commands: list[Command],
    base: Proof,
    index: Index,
    prover: Prover | None,
) -> bool:
    """
    Execute pending queries and proofs and track overall success.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.
    rules : sequence
        Horn clauses available for inference.
    commands : sequence
        Pending operations in source order.
    base : object
        Starting context for the operation.
    index : object
        Lookup structure for derived facts.
    prover : Prover
        Reasoning context with the current premises.

    Returns
    -------
    bool
        Whether the requested checks succeeded.
    """
    ok = True
    for command in commands:
        if command[0] == 'select':
            arg = command[1]
            label = getattr(arg, 'label', None)
            if label is not None:
                print(label)
            cols, body = arg
            print(' | '.join(cols))
            rows = project(cols, body, index, prover)
            for row in rows:
                print(' | '.join(row))
            print(f'({len(rows)} rows)')
            continue
        if command[0] == 'theorem':
            theorem = command[1]
            if prover:
                ok = prove(prover, 'theorem', theorem.name, prover.rule(theorem)) and ok
                continue
            # @ cannot occur in source, so these constants are arbitrary and fresh.
            fresh = {v: '@' + v[1:] for v in variables(theorem.body)}
            local = facts.copy()
            for a in theorem.body:
                local.setdefault(substitute(a, fresh), 'assumption')
            proof, _ = close(local, rules)
            verify(proof, local, rules)
            goal, title = substitute(theorem.head, fresh), str(theorem)
        else:
            goal = command[1]
            title = render(goal)
            if prover:
                ok = prove(prover, 'goal', title, prover.atom(goal, {})) and ok
                continue
            proof = base
        if goal in proof:
            print('PROVED', title)
            explain(goal, proof)
        else:
            witness = (
                counterexample(index, command[1])
                if command[0] == 'theorem'
                else (opposite(goal),)
                if opposite(goal) in base
                else None
            )
            if witness:
                print('DISPROVED', title)
                for literal in witness:
                    explain(literal, base)
            else:
                print('UNKNOWN', title)
            ok = False
    return ok


# !SECTION
