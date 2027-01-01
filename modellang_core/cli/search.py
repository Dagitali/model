"""
:mod:`modellang_core.cli.search` module.

Handle proof search arguments, terminal output, and exit codes.
"""

import argparse
import json
import sys
from pathlib import Path

from ..logic.proofs.search import DEFAULT_BUDGET, MAX_BUDGET, search_proofs
from ..presentation.search import format_search
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the search command.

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
        prog='model search',
        description=(
            'Bounded automatic proof search. Generated steps never modify the ontology.'
        ),
    )
    parser.add_argument('file', help='ontology path or - for standard input')
    parser.add_argument(
        '--goal',
        help='short or qualified name, or exact ground goal name from --json',
    )
    parser.add_argument(
        '--budget',
        type=int,
        default=DEFAULT_BUDGET,
        help='solver calls per goal including replay '
        f'(1-{MAX_BUDGET}, default: %(default)s)',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        help='write a JSON array of reports',
    )
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        path = None if args.file == '-' else Path(args.file)
        rows = search_proofs(
            sys.stdin.read() if path is None else path.read_text(encoding='utf8'),
            path,
            goal=args.goal,
            budget=args.budget,
        )
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            for row in rows:
                prerequisites = row.get('prerequisites', [])
                assert isinstance(prerequisites, list)
                for prior in prerequisites:
                    print(format_search(prior))
                print(format_search(row))
        return 0 if all(r['status'] == 'PROVED' for r in rows) else 1
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


# !SECTION
