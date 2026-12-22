"""Check a local installation without writing files or fetching packages."""

import argparse
import json
import sys


def check():
    from importlib import import_module

    from . import v1
    from .si import parse_unit

    for dep in ('sympy', 'rdflib', 'z3'):
        import_module(dep)
    source = """ontology: Shapes
version: 0.7
imports:
  geo: std.geometry
instances:
  S: geo.Square
"""
    from pathlib import Path

    from .reasoning import Request, execute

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
        source='ontology: Check\nversion: 0.27\n',
    )
    if result['status'] != 'PROVED':
        raise ValueError('symbolic probability check failed')
    return ['dependencies', 'standard library', 'SI dimensions', 'symbolic probability']


def command(
    argv,
):
    parser = argparse.ArgumentParser(prog='model self-test', description=__doc__)
    parser.add_argument(
        '--json',
        action='store_true',
        help='emit machine-readable results',
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code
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
