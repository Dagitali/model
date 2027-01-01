"""
:mod:`modellang_core.cli.modal` module.

Handle modal arguments, terminal output, and exit status.
"""

import argparse
import json
from pathlib import Path

from ..language.syntax import parse
from ..natural_language.modal import decode, encode, inspect_frame
from .reporting import run_report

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


# !SECTION
