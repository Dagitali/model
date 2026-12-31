"""
:mod:`modellang_core.natural_language.modal` module.

Controlled English for modal formula fragments, without inventing a frame.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import deque
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..commands import run_report
from ..kernel import require
from ..language.syntax import parse
from ..lexical import ID
from ..logic.frames import agent_snapshot

if TYPE_CHECKING:
    from ..logic.horn import Program

# SECTION: CONSTANTS


COMMA_PREFIX = {
    'necessarily': '□',
    'possibly': '◇',
    'contingently': 'contingently ',
    'actually': '@',
}
PREFIX = {
    'it is necessary that ': '□',
    'it is possible that ': '◇',
    'it is impossible that ': '¬◇',
    'it is not the case that ': '¬',
}
VERBS = {'might': '◇', 'may': '◇', 'must': '□', 'cannot': '¬◇'}
WEATHER = {
    'it rains': 'Raining',
    'it is raining': 'Raining',
    'it is not raining': '¬Raining',
    'the ground is wet': 'GroundWet',
    'the ground must be wet': '□GroundWet',
}


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _render_command(
    args: argparse.Namespace,
) -> str:
    """
    Translate a modal fragment or inspect a saved frame.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed action and its text or ontology arguments.

    Returns
    -------
    str
        Translation or indented JSON for a structured result.
    """
    match args.action:
        case 'encode':
            return encode(args.text)
        case 'decode':
            return decode(args.text)
        case 'roundtrip':
            formula = encode(args.text)
            result = dict(formula=formula, english=decode(formula), verified=True)
        case _:
            program = parse(args.file.read_text(encoding='utf8'), args.file)
            request = (
                ['agents']
                if args.action == 'agents'
                else ['ask', args.world, args.formula]
            )
            result = inspect_frame(program, request)
    return json.dumps(result, ensure_ascii=False, indent=2)


# !SECTION


# SECTION: FUNCTIONS


def cap(
    word: str,
) -> str:
    """
    Capitalize the initial letter of a word.

    Parameters
    ----------
    word : str
        Word from the controlled vocabulary.

    Returns
    -------
    str
        Phrase with its first letter capitalized.
    """
    return word[0].upper() + word[1:]


def command(
    argv: list[str],
) -> int:
    """
    Run the modal command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model modal',
        description=(
            'Controlled English for modal formula fragments, without inventing a frame.'
        ),
    )
    actions = parser.add_subparsers(dest='action', required=True)
    for action in ('encode', 'decode', 'roundtrip'):
        actions.add_parser(action).add_argument('text')
    actions.add_parser(
        'agents',
        help="show each agent's knowledge and belief alternatives",
    ).add_argument('file', type=Path)
    ask = actions.add_parser('ask', help='evaluate a formula at a named world')
    ask.add_argument('file', type=Path)
    ask.add_argument('world')
    ask.add_argument('formula')
    return run_report(parser, argv, _render_command)


def decode(
    text: str,
) -> str:
    """
    Render a modal expression in controlled English.

    Parameters
    ----------
    text : str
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
    from ..logic.modal import parse_formula

    def clause(
        t: tuple[Any, ...],
    ) -> str:
        """
        Express a modal formula as a controlled English clause.

        Parameters
        ----------
        t : object
            Term or expression subtree being processed.

        Returns
        -------
        str
            English rendering of the clause.

        Raises
        ------
        ValueError
            If the clause is outside the reversible English fragment.
        """
        match t:
            case ('atom', name):
                return {'Raining': 'it rains', 'GroundWet': 'the ground is wet'}.get(
                    name,
                    name,
                )
            case ('member', c, x):
                return f'{x} is {'an' if c[0].lower() in 'aeiou' else 'a'} {c}'
            case ('subset', c, d):
                return f'every {c} is {'an' if d[0].lower() in 'aeiou' else 'a'} {d}'
            case ('¬', ('◇', a)):
                return 'it is impossible that ' + clause(a)
            case ('¬', ('atom', 'Raining')):
                return 'it is not raining'
            case ('¬', a):
                return 'it is not the case that ' + clause(a)
            case (op, agent, a) if op in ('knows', 'believes'):
                return f'{agent} {op} that ' + clause(a)
            case ('□', ('atom', 'GroundWet')):
                return 'the ground must be wet'
            case ('⇒', a, b):
                return f'if {clause(a)}, then {clause(b)}'
            case (op, a) if op in ('□', '◇', '@', 'contingent'):
                return {
                    '□': 'necessarily, ',
                    '◇': 'it is possible that ',
                    '@': 'actually, ',
                    'contingent': 'contingently, ',
                }[op] + clause(a)
        raise ValueError('formula is outside the reversible modal English fragment')

    tree = parse_formula(text)
    sentence = clause(tree)
    if sentence.startswith(
        (
            'it ',
            'the ',
            'if ',
            'every ',
            'necessarily, ',
            'actually, ',
            'contingently, ',
        ),
    ):
        sentence = cap(sentence)
    require(
        parse_formula(encode(sentence)) == tree,
        'English rendering would change the formula',
    )
    return sentence + '.'


def encode(
    text: str,
) -> str:
    """
    Encode a controlled modal sentence.

    Parameters
    ----------
    text : str
        One supported English sentence.

    Returns
    -------
    str
        Canonical modal expression.

    Raises
    ------
    ValueError
        If the sentence does not match the supported grammar.
    """

    from ..logic.modal import parse_formula

    # Each prefix or conditional consumes its own comma before its caller
    # reads the next clause.
    parts = deque(' '.join(text.split()).removesuffix('.').split(', '))

    def clause(
        s: str,
    ) -> str:
        """
        Translate a controlled clause to a modal formula.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        str
            MODEL expression for the clause.

        Raises
        ------
        ValueError
            If the clause is outside the reversible English fragment.
        """
        lower = s.lower()
        if lower in WEATHER:
            return WEATHER[lower]
        if parts and lower.startswith('if '):
            premise = clause(s[3:])
            require(parts, 'expected a conclusion after the premise')
            conclusion = parts.popleft()
            if conclusion.lower().startswith('then '):
                conclusion = conclusion[5:]
            return f'({premise} ⇒ {clause(conclusion)})'
        if parts and lower in COMMA_PREFIX:
            return COMMA_PREFIX[lower] + clause(parts.popleft())
        if m := re.fullmatch(rf'({ID}) (knows|believes) that (.+)', s, re.I):
            return f'{m[1]} {m[2].lower()} {clause(m[3])}'
        for phrase, op in PREFIX.items():
            if lower.startswith(phrase):
                return op + clause(s[len(phrase) :])
        if m := re.fullmatch(rf'every ({ID}) is (?:an? )?({ID})', s, re.I):
            return f'({cap(m[1])} ⊆ {cap(m[2])})'
        if m := re.fullmatch(
            rf'({ID}) (is|might be|may be|must be|cannot be) (?:an? )?({ID})',
            s,
            re.I,
        ):
            require(
                m[1].lower() not in {'it', 'he', 'she', 'they', 'someone'},
                'supply a named individual',
            )
            verb = m[2].lower().split()[0]
            return VERBS.get(verb, '') + f'{cap(m[3])}({m[1]})'
        if re.fullmatch(ID, s):
            return s
        raise ValueError('outside modal English: ' + s)

    formula = clause(parts.popleft())
    require(not parts, 'unexpected clause after modal sentence')
    parse_formula(formula)
    return formula


def inspect_frame(
    program: Program,
    args: list[str],
) -> dict[str, Any]:
    """
    Inspect agent relations or evaluate a world query.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.
    args : sequence
        Operands in the order supplied by the caller.

    Returns
    -------
    dict
        Agent relations or the requested modal verdict.
    """
    schema = getattr(program[1], 'schema', {})
    frame = schema.get('modal', {}).get(schema.get('namespace'))
    require(frame, 'expected a modal frame')
    if args == ['agents']:
        return agent_snapshot(frame)
    from ..logic.modal import query

    require(len(args) >= 3 and args[0] == 'ask', 'expected agents or ask WORLD FORMULA')
    return query(frame, args[1], ' '.join(args[2:]))


# !SECTION
