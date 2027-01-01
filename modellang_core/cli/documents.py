"""
:mod:`modellang_core.cli.documents` module.

Parse document commands and write reports, warnings, and diagnostics.
"""

import argparse
import json
import sys
from pathlib import Path

from ..documents.review import build_document, review_document
from ..documents.tracing import trace_document
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the document command.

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
        prog='model document',
        description=(
            'Offline English document extraction, reproducible '
            'review and source tracing.'
        ),
    )
    modes = cli.add_subparsers(dest='action', required=True)
    for action in ('review', 'build', 'trace'):
        parser = modes.add_parser(action)
        parser.add_argument('file', type=Path)
        parser.add_argument('-o', '--output', type=Path, help='create a new file')
        if action == 'build':
            parser.add_argument(
                '--review',
                type=Path,
                help='apply decisions from a matching review',
            )
            parser.add_argument(
                '--strict',
                action='store_true',
                help='fail if any sentence is still on hold',
            )
            parser.add_argument('--name', default='Document')
        if action == 'trace':
            parser.add_argument(
                '--against',
                type=Path,
                help='verify quotations against original document',
            )
    args = parse_arguments(cli, argv)
    if isinstance(args, int):
        return args
    try:
        if args.action == 'build':
            decisions = (
                json.loads(args.review.read_text(encoding='utf8'))
                if args.review
                else None
            )
            result = build_document(
                args.file,
                args.name,
                review=decisions,
                strict=args.strict,
            )
            out, held = result['model'], result['held']
            assert isinstance(out, str) and isinstance(held, list)
            if held:
                print('Held for review — ' + ', '.join(held), file=sys.stderr)
        else:
            data = (
                review_document(args.file)
                if args.action == 'review'
                else trace_document(args.file.read_text(encoding='utf8'), args.against)
            )
            out = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        if args.output:
            with args.output.open('x', encoding='utf8') as f:
                f.write(out)
        else:
            sys.stdout.write(out)
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


# !SECTION
