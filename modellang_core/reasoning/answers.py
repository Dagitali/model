"""
:mod:`modellang_core.reasoning.answers` module.

Explain ground questions and universal claims using proof or solver evidence.
"""

from ..logic.horn import Command, Program
from ..presentation.explanations import explain
from ..presentation.rendering import render
from ..verification.certificates import certificate

# SECTION: FUNCTIONS


def answer(
    program: Program,
    request: Command,
) -> tuple[str, str]:
    """
    Explain the verdict using replayed steps or solver evidence.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    request : Command
        Ground goal or theorem to explain.

    Returns
    -------
    tuple[str, str]
        Verdict and human-readable explanation.

    Raises
    ------
    ValueError
        If the request selects rows instead of asking for a proof.
    """
    from ..logic.horn import close, counterexample, opposite
    from ..logic.proofs.prover import Prover
    from ..logic.proofs.search import solve

    name, facts, rules, _ = program
    if request[0] == 'select':
        raise ValueError('expected a proof request')
    if request[0] == 'theorem':
        goal, given = request[1].head, request[1].body
    else:
        goal, given = request[1], ()
    schema = getattr(facts, 'schema', {})
    if not schema.get('formulas') and not schema.get('induction'):
        closure, _ = close(facts | dict.fromkeys(given, 'assumption'), rules)
        evidence: list[Command] = []
        if goal in closure:
            evidence = [request]
        elif not given and opposite(goal) in closure:
            evidence = [('prove', opposite(goal))]
        elif given and request[0] == 'theorem':
            witness = counterexample(close(facts, rules)[1], request[1])
            if witness:
                evidence = [('prove', literal) for literal in witness]
        if evidence:
            doc = certificate((name, facts, rules, evidence))
            from ..logic.learning import support

            details = explain(doc['payload'], 'beginner', False)
            status = 'PROVED' if evidence == [request] else 'DISPROVED'
            return status, '\n'.join([*support(facts, doc['payload']), details])
        # With only positive Horn clauses, the least model extended by
        # the assumed class supplies a witness. Making every class true
        # supplies a second model in which the implication holds.
        if (
            not schema
            and len(given) == 1
            and given[0][:2] == goal[:2]
            and goal[0] == 'isa'
            and goal[1].startswith('?')
            and all(p == 'isa' for p, _, _ in facts)
            and all(p == 'isa' for rule in rules for p, _, _ in (*rule.body, rule.head))
        ):
            return 'UNKNOWN', (
                f'Countermodel: {given[0][2]}(@1) = true, {goal[2]}(@1) = false. '
                'The rule can also hold. The opposite has not been proved either.'
            )
    if 'formulas' in schema:
        prover = Prover(facts, rules)
        expr = (
            prover.rule(request[1])
            if request[0] == 'theorem'
            else prover.atom(goal, {})
        )
        result = solve(prover, request[0], '', expr)
        explanation = result.get('explanation', '')
        if result['status'] in ('PROVED', 'REFUTED'):
            status = 'DISPROVED' if result['status'] == 'REFUTED' else 'PROVED'
            lines = ['Solver evidence · ' + result['method'], *result['selected']]
            if explanation:
                lines.append(explanation)
            return status, '\n'.join(lines)
        if result['reason'] != 'neither side entailed':
            return 'INCONCLUSIVE', result['reason']
        if explanation:
            return 'UNKNOWN', explanation
    condition = f' given {render(given[0])}' if given else ''
    return (
        'UNKNOWN',
        f'The available facts and rules do not establish {render(goal)}{condition}. '
        'The opposite has not been proved either.',
    )


# !SECTION
