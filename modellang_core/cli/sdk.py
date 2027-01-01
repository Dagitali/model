"""
:mod:`modellang_core.cli.sdk` module.

Connect the SDK JSON Lines transport to the terminal streams.
"""

import argparse
import sys

from ..sdk.protocol import serve
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Start the SDK transport on standard input and output.

    Parameters
    ----------
    argv : list of str
        Arguments following the sdk command.

    Returns
    -------
    int
        Zero on completion or the argument parser exit code.
    """
    parser = argparse.ArgumentParser(
        prog='model sdk',
        description='Process local SDK v1 JSON Lines requests on stdin. '
        'Methods: check, ask, select, infer.',
        epilog='Use trusted input only. File requests can read local MODEL files.',
    )
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    serve(getattr(sys.stdin, 'buffer', sys.stdin), sys.stdout)
    return 0


# !SECTION
