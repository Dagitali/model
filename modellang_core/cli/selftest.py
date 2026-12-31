"""
:mod:`modellang_core.cli.selftest` module.

Check a local installation without writing files or fetching packages.
"""

import argparse
import json
import sys

from ..commands import parse_arguments

# SECTION: FUNCTIONS


def check() -> list[str]:
    """
    Exercise installed dependencies and list successful checks.

    Returns
    -------
    list
        Names of the completed installation checks.

    Raises
    ------
    ValueError
        If an installation check fails.
    """
    from importlib import import_module

    from .. import v1
    from ..science.si import parse_unit

    for dep in ('sympy', 'rdflib', 'z3'):
        import_module(dep)
    source = """ontology: Shapes
version: 1
imports:
  geo: std.geometry
instances:
  S: geo.Square
"""
    from pathlib import Path

    from ..reasoning.execution import execute
    from ..reasoning.routing import Request

    # Supply a fixed resolution root for the in-memory standard import.
    proof = execute(
        Request('prove', 'S is_a geo.Rectangle'),
        source,
        Path(__file__).resolve().with_suffix('.model'),
    )
    if proof.status != 'PROVED':
        raise ValueError('geometry import did not prove class inclusion')
    if parse_unit('N').dimensions != parse_unit('kg*m/s^2').dimensions:
        raise ValueError('inconsistent installed SI definitions')
    result = v1.infer(
        'prove',
        'probability(A) + probability(not A) = 1',
        source='ontology: Check\nversion: 1\n',
    )
    if result['status'] != 'PROVED':
        raise ValueError('symbolic probability check failed')
    return ['dependencies', 'standard library', 'SI dimensions', 'symbolic probability']


def command(
    argv: list[str],
) -> int:
    """
    Run the installation self-test command.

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
        prog='model self-test',
        description=(
            'Check a local installation without writing files or fetching packages.'
        ),
    )
    parser.add_argument(
        '--json',
        action='store_true',
        help='emit machine-readable results',
    )
    args = parse_arguments(parser, argv)
    if isinstance(args, int):
        return args
    try:
        passed = check()
    except (ImportError, ValueError, OSError, RuntimeError) as exc:
        print(
            json.dumps(dict(ok=False, error=str(exc)))
            if args.json
            else f'model self-test: {exc}',
            file=sys.stderr,
        )
        return 1
    print(
        json.dumps(dict(ok=True, checks=passed))
        if args.json
        else 'PASS — ' + ', '.join(passed),
    )
    return 0


# !SECTION
