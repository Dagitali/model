"""
:mod:`modellang_core.cli.discovery` module.

Handle discovery, conjecture, and refutation commands.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..discovery.analysis import analyze
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the discovery command.

    Parameters
    ----------
    argv : list[str]
        Discovery command name followed by its arguments.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(prog='model ' + argv[0])
    parser.add_argument('file', type=Path)
    parser.add_argument('--ask')
    for flag in ('prove', 'explain', 'json'):
        parser.add_argument('--' + flag, action='store_true')
    args = parse_arguments(parser, argv[1:])
    if isinstance(args, int):
        return args
    try:
        rows = analyze(
            args.file.read_text(encoding='utf8'),
            args.file,
            prove=args.prove or argv[0] == 'refute',
            question=args.ask,
        )
        if argv[0] == 'refute':
            rows = [r for r in rows if r['status'] == 'REFUTED']
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        if not rows:
            print('No matching discoveries.')
        for row in rows:
            print(*(row[k] for k in ('status', 'name', 'statement') if row.get(k)))
            if not (args.explain or args.ask):
                continue
            print(f'  {row['english']}')
            if 'trials' in row:
                print(
                    f'  Observed support {row['support']}/{row['trials']}, '
                    f'confidence {row['confidence'] or 'undefined'}',
                )
            if isinstance(proof := row.get('proof'), dict):
                for case in proof['cases']:
                    print(f'  {case['case']} [{case['status']}] {case['detail']}')
                if 'counterexample' in proof:
                    print('  Counterexample', json.dumps(proof['counterexample']))
            if 'prediction' in row and row['status'] != 'REFUTED':
                print('  Predicted next term', row['prediction'])
            if 'attempt' in row:
                print('  Check —', row['attempt'])
            if 'dependencies' in row:
                print('  Premises —', row['dependencies'])
            if isinstance(witness := row.get('counterexample'), dict):
                print('  Counterexample —', witness['individual'])
                for pred, _, value in witness['facts']:
                    print('    is a' if pred == 'isa' else f'    {pred} =', value)
        return 0
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 1


# !SECTION
