"""
:mod:`modellang_core.cli.sdk` module.

Start the trusted SDK stream or opt into local reasoning services.
"""

import argparse
import os
import sys

from ..sdk.protocol import serve
from .arguments import parse_arguments

# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Start the requested SDK transport.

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
        epilog='Default JSON Lines mode can read local files. '
        'REST and MCP accept only inline source. Set MODEL_SERVICE_TOKEN for REST.',
    )
    transport = parser.add_mutually_exclusive_group()
    transport.add_argument(
        '--rest',
        metavar='PORT',
        type=int,
        help='Serve inline requests on authenticated IPv4 loopback',
    )
    transport.add_argument(
        '--mcp',
        action='store_true',
        help='Serve inline MCP tools over standard streams',
    )
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    if args.mcp:
        from ..sdk import mcp

        mcp.serve(sys.stdin.buffer, sys.stdout.buffer)
        return 0
    if args.rest is not None:
        from ..sdk.rest import Server

        if not 1 <= args.rest <= 65535:
            print('model sdk: Expected a port from 1 to 65535', file=sys.stderr)
            return 2
        try:
            with Server(args.rest, os.environ.get('MODEL_SERVICE_TOKEN', '')) as server:
                server.serve_forever()
        except (ValueError, OSError) as exc:
            print(f'model sdk: {exc}', file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            return 130
        return 0
    serve(getattr(sys.stdin, 'buffer', sys.stdin), sys.stdout)
    return 0


# !SECTION
