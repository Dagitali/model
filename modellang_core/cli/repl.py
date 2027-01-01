"""
:mod:`modellang_core.cli.repl` module.

Start the shell and drive terminal or scripted input.
"""

import argparse
import sys
from pathlib import Path

from ..interactive.repl import Repl
from ..interactive.repl_help import HELP
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the interactive command.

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
        prog='model repl',
        description='Interactive MODEL ontology workspace with transactional edits.',
        epilog=HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument('file', nargs='?', type=Path)
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        session = Repl(args.file)
    except (OSError, ValueError, RecursionError) as exc:
        print(exc, file=sys.stderr)
        return 2
    interactive = sys.stdin.isatty()
    if interactive:
        try:
            import readline  # noqa: F401
        except ImportError:
            pass
        print(
            'MODEL · Try “Every square is a rectangle.” · :help for commands · :quit to exit',
        )
    failed = False
    while True:
        try:
            prompt = (
                '... '
                if session.block is not None
                else 'proof> '
                if session.proof
                else 'model> '
            )
            if session.feed(input(prompt if interactive else '')) is False:
                break
        except EOFError:
            if session.pending:
                print('Unresolved clarification discarded', file=sys.stderr)
                return 2
            if session.block is not None:
                print('Unfinished block discarded', file=sys.stderr)
                return 2
            break
        except KeyboardInterrupt:
            session.pending = None
            session.block = None
            print()
        except (ValueError, OSError, RecursionError) as exc:
            failed = True
            print('Error:', exc, file=sys.stderr)
    return 2 if failed and not interactive else 0


# !SECTION
