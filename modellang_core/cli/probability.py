"""
:mod:`modellang_core.cli.probability` module.

Handle probability arguments, terminal output, and exit status.
"""

import argparse
import json
import sys
from pathlib import Path

from ..commands import parse_arguments
from ..kernel import require
from ..language.syntax import parse
from ..natural_language.probability import decode, encode

# SECTION: FUNCTIONS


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
    args = parse_arguments(cli, argv)
    if isinstance(args, int):
        return args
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


# !SECTION
