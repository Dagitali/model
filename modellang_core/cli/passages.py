"""
:mod:`modellang_core.cli.passages` module.

Handle passages arguments, terminal output, and exit status.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from ..natural_language.passages import compile_passage, equivalent
from .arguments import parse_arguments

# SECTION: PROTECTED FUNCTIONS


def _read(
    path: Path,
) -> str:
    """
    Read the selected file or standard input.

    Parameters
    ----------
    path : Path
        Input path, with a dash denoting standard input.

    Returns
    -------
    str
        Decoded passage text.
    """
    return sys.stdin.read() if str(path) == '-' else path.read_text(encoding='utf8')


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the controlled English command.

    Parameters
    ----------
    argv : list[str]
        Command name followed by its operands and options.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(prog='model ' + argv[0])
    parser.add_argument('file', type=Path)
    compare = argv[0] == 'equivalent'
    if compare:
        parser.add_argument('other', type=Path)
    else:
        parser.add_argument('--name', default='Example')
        parser.add_argument('--report', action='store_true')
        parser.add_argument(
            '--temporal',
            action='store_true',
            help='translate dated roles',
        )
        parser.add_argument('--today', help='reference day for currently (YYYY-MM-DD)')
    args = parse_arguments(parser, argv[1:])
    if isinstance(args, int):
        return args

    result: object
    try:
        if compare:
            if str(args.file) == str(args.other) == '-':
                parser.print_usage(sys.stderr)
                print(
                    f'{parser.prog}: error: only one file may be stdin',
                    file=sys.stderr,
                )
                return 2
            result = equivalent(_read(args.file), _read(args.other))
        else:
            text = _read(args.file)
            if (
                args.temporal
                or args.today
                or re.search(r'\b(?:was|became|is currently)\b', text, re.I)
            ):
                from ..natural_language.time import compile_time

                report = compile_time(text, args.name, args.today)
            else:
                report = compile_passage(text, args.name)
            result = report if args.report else report['model']
        print(
            result
            if isinstance(result, str)
            else json.dumps(result, ensure_ascii=False, indent=2),
        )
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


# !SECTION
