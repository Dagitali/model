"""
:mod:`modellang_core.conversation` module.

One controlled-English sentence per turn, compiled into native MODEL.
"""

import re
from functools import partial

from .lexical import ID, NATURAL
from .logic.horn import Command, Program
from .natural_language.passages import ADJECTIVE, concept, question, statement
from .presentation import explain
from .rendering import render
from .verification.certificates import certificate

# SECTION: CONSTANTS


VALUE = rf'(?:{ID}|{NATURAL})'
ENGLISH_HELP = """# Add class and property rules, facts, and explicit denials.
Every square is a rectangle.
Every rectangle has 4 sides.
Tile is a square.
Tile is not a triangle.
No square is a circle.
Tile does not have 3 sides.
# Ask yes/no questions. Use Why? immediately after the answer to explain it.
Is Tile not a circle?
Is Tile a rectangle?
Does Tile have 4 sides?
Why?
Is every square a rectangle?
# Retrieve property values and list matching objects.
How many sides does Tile have?
Which objects are rectangles?"""


# !SECTION


# SECTION: FUNCTIONS


def translate(
    line: str,
) -> tuple[str, str]:
    """
    Translate a complete sentence to a REPL operation and argument.

    Parameters
    ----------
    line : str
        Input line to interpret.

    Returns
    -------
    tuple
        Operation name and native argument.

    Raises
    ------
    ValueError
        If the input is incomplete or ambiguous.
    """
    text = ' '.join(line.split())

    match = partial(re.fullmatch, string=text, flags=re.I | re.ASCII)

    if m := match(rf'How many ({ID}) does ({ID}) have\?'):
        return 'select', f'?value where {m[2]} has_a {m[1]} ?value'
    if m := match(rf'Does ({ID}) have ({NATURAL}) ({ID})\?'):
        return 'prove', f'{m[1]} has_a {m[3]} {m[2]}'
    if m := match(rf'(?:Every|Each) ({ID}) has ({NATURAL}) ({ID})\.'):
        return 'rule', f'?x is_a {concept(m[1])} ⇒ ?x has_a {m[3]} {m[2]}'
    if m := match(rf'({ID}) has ({NATURAL}) ({ID})\.'):
        return 'fact', f'{m[1]} has_a {m[3]} {m[2]}'
    if match(r'.* (?:have|has) (?:a|an|no|not) .+'):
        raise ValueError('Give an explicit property and value.')
    if m := match(rf'Is ({ID}) an? ({ID})\?'):
        return 'prove', f'{m[1]} is_a {concept(m[2])}'
    if m := match(rf'Does ({ID}) have ({ID}) ({VALUE})\?'):
        return 'prove', f'{m[1]} has_a {m[2]} {m[3]}'
    if m := match(rf'Is every ({ID}) an? ({ID})\?'):
        return 'theorem', f'?x is_a {concept(m[1])} ⇒ ?x is_a {concept(m[2])}'
    if m := match(rf'Which objects are ({ID})\?'):
        return 'select', f'?x where ?x is_a {concept(m[1], True)}'
    if m := match(rf'(?:Every|Each) ({ID}) has ({ID}) ({VALUE})\.'):
        return 'rule', f'?x is_a {concept(m[1])} ⇒ ?x has_a {m[2]} {m[3]}'
    if m := match(rf'({ID}) has ({ID}) ({VALUE})\.'):
        return 'fact', f'{m[1]} has_a {m[2]} {m[3]}'
    if match(
        rf'(?:(?:Every|Each) {ID} is an? {ID}|All {ID} are {ID}|{ID} is an? {ID})\.',
    ):
        kind, a, b = statement(text[:-1])
        if kind == 'all':
            return 'rule', f'?x is_a {a} ⇒ ?x is_a {b}'
        if kind == 'fact':
            return 'fact', f'{a} is_a {b}'
    if m := match(rf'Is every ({ID}) ({ADJECTIVE})\?'):
        return 'theorem', f'?x is_a {concept(m[1])} ⇒ ?x is_a {concept(m[2])}'
    if m := match(rf'(?:Every|Each) ({ID}) is ({ADJECTIVE})\.'):
        return 'rule', f'?x is_a {concept(m[1])} ⇒ ?x is_a {concept(m[2])}'
    adjective = match(
        rf'(?:Is {ID} (?:not )?{ADJECTIVE}\?|{ID} is (?:not )?{ADJECTIVE}\.)',
    )
    if adjective or match(
        rf'(?:Does {ID} (?:not )?{ID} {ID}\?|{ID} (?:does not )?{ID} {ID}\.)',
    ):
        asking = text.endswith('?')
        action = 'prove' if asking else 'fact'
        kind, a, b = statement(question(text[:-1]) if asking else text[:-1])
        sign = '¬' if kind in ('negative', 'deny_relation') else ''
        if kind in ('relation', 'deny_relation'):
            return action, f'{sign}{a} has_a {b[0]} {b[1]}'
        if adjective and kind in ('fact', 'negative'):
            return action, f'{sign}{a} is_a {b}'
    raise ValueError('Unsupported sentence. Use :help for controlled-English examples.')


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
    from .logic.horn import close, counterexample, opposite
    from .logic.proofs.prover import Prover
    from .logic.proofs.search import solve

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
            from .logic.learning import support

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
        f'The available facts and rules do not establish {render(goal)}{condition}. The opposite has not been proved either.',
    )


def temporary(
    source: str,
    kind: str,
    arg: str,
) -> str:
    """
    Build a temporary MODEL section for a conversational query.

    Parameters
    ----------
    source : str
        Source text to interpret.
    kind : str
        Category of declaration or operation.
    arg : str
        Argument following the operation name.

    Returns
    -------
    str
        Source fragment for the temporary operation.

    Raises
    ------
    ValueError
        If the temporary question is malformed.
    """
    label = 'repl_query'
    while label in source:
        label += '_'
    if kind == 'prove':
        section = 'prove' if re.search(r'(?m)^prove\s*:', source) else 'proofs'
        return f'{section}:\n  - {arg}'
    if kind == 'theorem':
        given, goal = arg.split(' ⇒ ')
        arg = f'?x where {given} ∧ {goal}'
    match = re.fullmatch(r'(.+?)\s+where\s+(.+)', arg, re.I)
    if not match:
        raise ValueError('use :select ?x where ?x is_a Square')
    return f'queries:\n  {label}:\n    select: {match[1]}\n    where: {match[2]}'


# !SECTION
