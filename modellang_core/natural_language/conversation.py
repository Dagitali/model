"""
:mod:`modellang_core.natural_language.conversation` module.

One controlled-English sentence per turn, compiled into native MODEL.
"""

import re
from functools import partial

from ..lexical import ID, NATURAL
from .passages import ADJECTIVE, concept, question, statement

# SECTION: CONSTANTS


VALUE = rf'(?:{ID}|{NATURAL})'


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


# !SECTION
