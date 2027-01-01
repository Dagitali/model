"""
:mod:`modellang_core.cli.si` module.

Handle SI arguments, terminal output, and exit status.
"""

import argparse
import re
import sys

from ..science.si import OPERATIONS, UsageError, evaluate
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the SI command.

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
        prog='model si',
        description='Convert SI quantities and compare dimensions.',
    )
    commands = parser.add_subparsers(dest='operation', required=True)
    for op, (pattern, description) in OPERATIONS.items():
        usage = (
            '%(prog)s [-h] ' + ('[--interval] ' if pattern else '') + pattern
        ).strip()
        p = commands.add_parser(
            op,
            help=description,
            description=description,
            usage=usage,
        )
        p.set_defaults(interval=False, terms=[])
        if pattern:
            p.add_argument('terms', nargs='+', metavar='ARG', help=pattern)
            p.add_argument(
                '--interval',
                action='store_true',
                help='treat temperatures as differences',
            )
    # argparse treats negative fractions and scientific notation as flags.
    if (
        argv
        and argv[0] in ('convert', 'add', 'subtract')
        and '--' not in argv
        and any(re.match(r'^-[.0-9]', a) for a in argv[1:])
    ):
        flags = [
            a for a in argv[1:] if a.startswith('-') and not re.match(r'^-[.0-9]', a)
        ]
        argv = [argv[0], *flags, '--', *(a for a in argv[1:] if a not in flags)]
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        print(evaluate(args.operation, args.terms, args.interval))
    except UsageError as exc:
        print(f'model si: {exc}', file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f'model si {args.operation}: {exc}', file=sys.stderr)
        return 1
    return 0


# !SECTION
