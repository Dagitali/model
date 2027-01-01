"""
:mod:`modellang_core.cli.analogy` module.

Handle analogy command arguments and terminal output.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..analogy import suggest_analogies, transfer_analogy
from ..analogy.mapping import plan_text
from ..analogy.verification import read_plan
from ..kernel import require
from ..presentation.analogy import display_analogy
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the analogy command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.

    Raises
    ------
    ValueError
        Handled locally for a rank outside the returned candidates.
    """
    parser = argparse.ArgumentParser(
        prog='model analogy',
        description=(
            'Structural suggestions and one-way, independently checked theory mappings.'
        ),
    )
    actions = parser.add_subparsers(dest='action', required=True)
    propose = actions.add_parser(
        'suggest',
        help='rank structurally similar symbol mappings',
    )
    propose.add_argument('source', type=Path)
    propose.add_argument('target', type=Path)
    propose.add_argument('--pin', action='append', default=[], metavar='SOURCE=TARGET')
    propose.add_argument(
        '--limit',
        type=int,
        default=5,
        help='maximum candidates to return, 1 to 20 (default: %(default)s)',
    )
    propose.add_argument(
        '--rank',
        type=int,
        help='rank to save with --output, starting at 1 within the returned candidates',
    )
    propose.add_argument(
        '-o',
        '--output',
        type=Path,
        help='write a new comparison plan',
    )
    verify = actions.add_parser('verify', help='check a comparison plan')
    verify.add_argument('plan', type=Path)
    verify.add_argument('--json', action='store_true')
    export = actions.add_parser(
        'transfer',
        help='generate rechecked target-only theorems',
    )
    export.add_argument('plan', type=Path)
    export.add_argument('-o', '--output', type=Path)
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        if args.action == 'verify':
            report, _ = read_plan(args.plan)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                display_analogy(report)
            return 0 if report['status'] == 'VERIFIED' else 1
        if args.action == 'suggest':
            pins = {}
            for pair in args.pin:
                k, sep, v = pair.partition('=')
                require(
                    k and sep and v and k not in pins,
                    'use unique --pin Source=Target',
                )
                pins[k] = v
            report = suggest_analogies(
                args.source,
                args.target,
                pins=pins,
                limit=args.limit,
            )
            if args.output:
                require(
                    args.rank is not None or report['best_ties'] == 1,
                    'multiple best candidates. Choose --rank or supply a --pin',
                )
                rank = 1 if args.rank is None else args.rank
                candidates = report['candidates']
                if not isinstance(candidates, list) or not 1 <= rank <= len(candidates):
                    raise ValueError('rank outside returned candidates')
                text = plan_text(
                    args.source,
                    args.target,
                    candidates[rank - 1]['map'],
                    args.output,
                )
            else:
                require(args.rank is None, '--rank requires an output file')
                text = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
        else:
            text = transfer_analogy(args.plan, args.output)
        if args.output:
            with args.output.open('x', encoding='utf8') as f:
                f.write(text)
        else:
            sys.stdout.write(text)
        return 0
    except (ValueError, OSError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


# !SECTION
