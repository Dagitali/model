"""
:mod:`modellang_core.conversation` module.

One controlled-English sentence per turn, compiled into native MODEL.
"""

import re
from functools import partial

from .advanced import concept, statement
from .certificates import certificate
from .logic.horn import ID, Command, Program
from .presentation import explain

# SECTION: CONSTANTS


VALUE = rf'(?:{ID}|0|[1-9][0-9]*)'
ENGLISH_HELP = """Every square is a rectangle.       add a class rule
Every rectangle has 4 sides.       add a property rule
Tile is a square.                   add a fact
Tile is not a triangle.             deny a classification
No square is a circle.              add a negative rule
Is Tile not a circle?               ask a negative question
Tile does not have 3 sides.         deny a specific property value
Is Tile a rectangle?                check a claim
Does Tile have 4 sides?             check a property
Is every square a rectangle?        check a universal rule
How many sides does Tile have?     retrieve property values
Which objects are rectangles?       list matching objects
Why?                                explain the last yes/no answer"""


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
    if m := match(rf'Does ({ID}) have (0|[1-9][0-9]*) ({ID})\?'):
        return 'prove', f'{m[1]} has_a {m[3]} {m[2]}'
    if m := match(rf'(?:Every|Each) ({ID}) has (0|[1-9][0-9]*) ({ID})\.'):
        return 'rule', f'?x is_a {concept(m[1])} ⇒ ?x has_a {m[3]} {m[2]}'
    if m := match(rf'({ID}) has (0|[1-9][0-9]*) ({ID})\.'):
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
    from .logic.horn import close, counterexample, opposite, render
    from .logic.prover import Prover
    from .logic.search import solve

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
            from .learning import support

            details = explain(doc['payload'], 'beginner', False)
            status = 'PROVED' if evidence == [request] else 'DISPROVED'
            return status, '\n'.join([*support(facts, doc['payload']), details])
    if 'formulas' in schema:
        prover = Prover(facts, rules)
        expr = (
            prover.rule(request[1])
            if request[0] == 'theorem'
            else prover.atom(goal, {})
        )
        result = solve(prover, request[0], '', expr)
        if result['status'] in ('PROVED', 'REFUTED'):
            return (
                'DISPROVED' if result['status'] == 'REFUTED' else 'PROVED'
            ), 'Solver evidence · ' + result['method'] + '\n' + '\n'.join(
                result['selected'],
            )
        if result['reason'] != 'neither side entailed':
            return 'INCONCLUSIVE', result['reason']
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
