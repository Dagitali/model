"""
:mod:`modellang_core.natural_language.probability` module.

Translate controlled English about probability and uncertainty.

Notes
-----
Reported beliefs survive a round trip without becoming assertions.
"""

import argparse
import json
import re
import sys
from functools import partial
from pathlib import Path

from ..kernel import require
from ..language.source import Node
from ..language.syntax import parse
from ..lexical import ID
from ..numeric_syntax import NUMBER, number

# SECTION: CONSTANTS


EVENT = rf'{ID}(?:\({ID}\))?'
WEATHER = {'rain': 'Raining', 'snow': 'Snowing', 'cloudy': 'Cloudy'}
WEATHER_TERMS = {event: word for word, event in WEATHER.items()}
MODES = {
    'is': '{}',
    'must be': '□{}',
    'might be': '◇{}',
    'is probably': 'likely({})',
    'is not known to be': 'not_known({})',
    'is not': '¬{}',
}


# !SECTION


# SECTION: FUNCTIONS


def cap(
    s: str,
) -> str:
    """
    Capitalize the first character of a phrase.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    str
        Phrase with initial capitalization.
    """
    return s[:1].upper() + s[1:]


def collect_claims(
    block: Node,
) -> dict[str, dict[str, object]]:
    """
    Check reversible wording without turning quoted claims into premises.

    Parameters
    ----------
    block : Node
        Labeled probability expressions with their source locations.

    Returns
    -------
    dict
        Canonical expressions and their English interpretations.

    Raises
    ------
    ValueError
        If a claim is unlabeled, unsupported, or noncanonical.
    """
    claims: dict[str, dict[str, object]] = {}
    for label, expression, node in block.mapping():
        node.check(re.fullmatch(ID, label) and expression, 'expected a labeled claim')
        with node.locate_errors():
            english = decode(expression)
            canonical = encode(english)
        node.check(canonical == expression, 'use the canonical claim expression')
        claims[label] = dict(expression=expression, english=english, asserted=False)
    return claims


def command(
    argv: list[str],
) -> int:
    """
    Run the probability command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    cli = argparse.ArgumentParser(
        prog='model probability',
        description=(
            'Round-trip probability and uncertainty fragments '
            'without asserting reported beliefs.'
        ),
    )
    commands = cli.add_subparsers(dest='action', required=True)
    for op in ('encode', 'decode', 'roundtrip'):
        commands.add_parser(op).add_argument('text')
    sub = commands.add_parser('explain')
    sub.add_argument('file', type=Path)
    sub.add_argument('expression')
    sub.add_argument(
        '--digits',
        type=int,
        help='include a display approximation with 1 to 100 significant digits',
    )
    args = cli.parse_args(argv)
    result: str | dict[str, object]
    try:
        if args.action == 'explain':
            from ..math.probability import engine

            _, facts, _, _ = parse(args.file.read_text(encoding='utf8'), args.file)
            schema = getattr(facts, 'schema', {})
            scope = schema.get('namespace', '')
            require(scope, 'load a probability model')
            calculator = engine(schema, scope)
            result = dict(calculator.result(args.expression, digits=args.digits))
        elif args.action == 'encode':
            result = encode(args.text)
        else:
            formula = args.text if args.action == 'decode' else encode(args.text)
            sentence = decode(formula)
            require(
                encode(sentence) == formula,
                'rendering would change the canonical expression',
            )
            result = (
                sentence
                if args.action == 'decode'
                else dict(formula=formula, english=sentence, verified=True)
            )
        print(
            result
            if isinstance(result, str)
            else json.dumps(result, ensure_ascii=False, indent=2),
        )
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(f'model probability: {exc}', file=sys.stderr)
        return 2


def decode(
    formula: str,
) -> str:
    """
    Render a probability expression in controlled English.

    Parameters
    ----------
    formula : str
        Expression to render.

    Returns
    -------
    str
        English wording for the expression.

    Raises
    ------
    ValueError
        If no supported wording preserves the expression.
    """

    match = partial(re.fullmatch, string=formula)

    if m := match(rf'probability\(({EVENT})\) = ({NUMBER})'):
        p = number(m[2], True)
        return f'The probability {'that' if '(' in m[1] else 'of'} {say(m[1])} is {p}.'
    if m := match(rf'probability\(({ID})\) (> |= 2 [*] )probability\(({ID})\)'):
        op = 'more likely than' if m[2].strip() == '>' else 'twice as likely as'
        return f'{cap(say(m[1]))} is {op} {say(m[3])}.'
    if m := match(rf'independent\(({ID}), ({ID})\)'):
        return f'{cap(say(m[1]))} and {say(m[2])} are independent.'
    if m := match(rf'likely\(({ID}) given ({ID})\)'):
        return f'Given that it is {say(m[2])}, {say(m[1])} is likely.'
    if m := match(rf'expectation\(({ID})\) = ({NUMBER})'):
        return f'The expected value of {m[1]} is {m[2]}.'
    if m := match(rf'(reported|believe)\(({EVENT})\)'):
        return (
            ('A source claims ' if m[1] == 'reported' else 'I believe ')
            + say(m[2])
            + '.'
        )
    for verb, pattern in MODES.items():
        if m := match(re.escape(pattern).replace(r'\{\}', rf'({ID})\(({ID})\)')):
            return f'{m[2]} {verb} a {m[1]}.'
    raise ValueError('outside reversible probability English')


def encode(
    text: str,
) -> str:
    """
    Encode a controlled probability sentence.

    Parameters
    ----------
    text : str
        One supported English sentence.

    Returns
    -------
    str
        Canonical probability expression.

    Raises
    ------
    ValueError
        If the sentence does not match the supported grammar.
    """
    s = ' '.join(text.split()).removesuffix('.')

    match = partial(re.fullmatch, string=s, flags=re.I | re.ASCII)

    if m := match(
        rf'There is an? ({NUMBER})% (?:chance of|probability(?: that)?) (.+)',
    ):
        p = number(m[1]) / 100
        require(0 <= p <= 1, 'percentage outside 0..100')
        return f'probability({name(m[2])}) = {p}'
    if m := match(rf'The probability (?:of|that) (.+) is ({NUMBER})'):
        return f'probability({name(m[1])}) = {number(m[2], True)}'
    if m := match(rf'({ID}) is (more likely than|twice as likely as) ({ID})'):
        op = '>' if m[2].lower().startswith('more') else '= 2 *'
        return f'probability({name(m[1])}) {op} probability({name(m[3])})'
    if m := match(rf'({ID}) and ({ID}) are independent'):
        return f'independent({name(m[1])}, {name(m[2])})'
    if m := match(rf'Given that (?:it is )?({ID}), ({ID}) is likely'):
        return f'likely({name(m[2])} given {name(m[1])})'
    if m := match(rf'The expected value of ({ID}) is ({NUMBER}|five)'):
        value = 5 if m[2].lower() == 'five' else number(m[2])
        return f'expectation({m[1]}) = {value}'
    if m := match(r'(A source claims|I believe) (?:that )?(.+)'):
        tag = 'reported' if m[1].lower().startswith('a ') else 'believe'
        return f'{tag}({name(m[2])})'
    if m := match(
        rf'({ID}) ({'|'.join(MODES)}) an? ({ID})',
    ):
        return MODES[m[2].lower()].format(f'{cap(m[3])}({m[1]})')
    raise ValueError('outside controlled probability English')


def name(
    s: str,
) -> str:
    """
    Translate a controlled phrase into an event identifier.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    str
        Event name for the phrase.
    """
    match = re.fullmatch(rf'({ID}) is an? ({ID})', s, re.I)
    if match:
        return f'{cap(match[2])}({match[1]})'
    require(re.fullmatch(ID, s), 'expected one event identifier or named membership')
    return WEATHER.get(s.lower(), cap(s))


def say(
    s: str,
) -> str:
    """
    Render a probability event in controlled English.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    str
        Controlled English event description.
    """
    m = re.fullmatch(rf'({ID})\(({ID})\)', s)
    if m:
        return f'{m[2]} is a {m[1]}'
    return WEATHER_TERMS.get(s, s)


# !SECTION
