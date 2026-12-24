"""
:mod:`modellang_core.dbcli` module.

Command-line interface for MODEL knowledge databases.
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .database import Database
from .query import why

# SECTION: FUNCTIONS


def command(
    argv,
):
    """
    Run the database command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    cli = argparse.ArgumentParser(
        prog='model db',
        description='Command-line interface for MODEL knowledge databases.',
    )
    commands = cli.add_subparsers(dest='action', required=True)
    for name, help_text in {
        'init': 'create a new database',
        'import': 'atomically load one or more MODEL files',
        'query': 'run a SELECT statement',
        'plan': 'show optimized patterns, SQL and SQLite plan',
        'storage': 'show written and shared proof rows',
        'history': 'list stored revisions',
        'search': 'show stored proof searches',
        'analogy': 'show stored mapping obligations and transfers',
        'citations': 'show document sources at a revision',
        'induction': 'inspect induction cases on a stored revision',
        'probability': 'evaluate an exact expression on a stored revision',
        'modal': 'check a modal formula in one stored world',
        'why': 'trace a materialized fact',
        'revert': 'append a copy of an earlier snapshot',
        'export': 'write a MODEL entry, linked IR or JSON snapshot to stdout',
        'migrate': 'verify and repack all revisions into a new schema-2 database',
        'backup': 'copy all ontologies and revisions to a new file',
        'restore': 'restore a database backup into a new file',
        'benchmark': 'time a synthetic chain workload in a temporary database',
    }.items():
        sub = commands.add_parser(name, help=help_text)
        if name == 'benchmark':
            sub.add_argument('--nodes', type=int, default=64)
            sub.add_argument('--repeat', type=int, default=5)
            continue
        sub.add_argument('database', type=Path)
        if name == 'import':
            sub.add_argument('files', type=Path, nargs='+')
            sub.add_argument('--dry-run', action='store_true')
            sub.add_argument('--rebuild', action='store_true')
        if name == 'migrate':
            sub.add_argument(
                '--keep-order',
                action='store_true',
                help='retain exact proof ordinals',
            )
        if name in ('backup', 'restore', 'migrate'):
            sub.add_argument('destination', type=Path)
        if name in ('query', 'plan'):
            sub.add_argument('statement')
        if name in (
            'why',
            'revert',
            'history',
            'export',
            'storage',
            'modal',
            'search',
            'analogy',
            'citations',
            'induction',
            'probability',
        ):
            sub.add_argument('scope', nargs='?' if name == 'history' else None)
        if name == 'probability':
            sub.add_argument('expression')
        if name == 'modal':
            sub.add_argument('world')
            sub.add_argument('formula')
        if name == 'why':
            sub.add_argument('fact')
        if name in (
            'query',
            'plan',
            'why',
            'export',
            'revert',
            'storage',
            'modal',
            'search',
            'analogy',
            'citations',
            'induction',
            'probability',
        ):
            sub.add_argument(
                '--at',
                required=name == 'revert',
                help='revision number or ISO time with UTC offset',
            )
        if name == 'export':
            sub.add_argument(
                '--format',
                choices=('model', 'ir', 'json'),
                default='model',
            )
    args = cli.parse_args(argv)
    action = args.action
    try:
        if action == 'benchmark':
            from .benchmark import measure

            result = measure(args.nodes, args.repeat)
        else:
            with Database(args.database, create=action == 'init') as db:
                if action == 'init':
                    result = dict(created=str(args.database))
                elif action == 'import':
                    with db.transaction(dry_run=args.dry_run):
                        revisions = [
                            db.load(
                                p.read_text(encoding='utf8'),
                                p,
                                rebuild=args.rebuild,
                            )
                            for p in args.files
                        ]
                    result = dict(committed=not args.dry_run, revisions=revisions)
                elif action == 'migrate':
                    result = db.migrate(args.destination, keep_order=args.keep_order)
                elif action == 'storage':
                    result = db.storage(args.scope, args.at)
                elif action == 'history':
                    result = db.history(args.scope)
                elif action in ('query', 'plan'):
                    result = db.query(args.statement, at=args.at, plan=action == 'plan')
                elif action == 'search':
                    result = db.search(args.scope, args.at)
                elif action == 'analogy':
                    result = db.analogy(args.scope, args.at)
                elif action == 'citations':
                    result = db.citations(args.scope, args.at)
                elif action == 'induction':
                    result = db.induction(args.scope, args.at)
                elif action == 'probability':
                    result = db.probability(args.scope, args.expression, args.at)
                elif action == 'modal':
                    result = db.modal(args.scope, args.world, args.formula, args.at)
                elif action == 'why':
                    result = why(db, args.scope, args.fact, args.at)
                elif action == 'revert':
                    result = db.revert(args.scope, args.at)
                elif action == 'export':
                    result = db.export(args.scope, args.at, args.format)
                else:
                    db.backup(args.destination)
                    result = dict(destination=str(args.destination))
        if isinstance(result, str):
            sys.stdout.write(result)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, OverflowError, sqlite3.Error, RecursionError) as exc:
        print(f'model db {action}: {exc}', file=sys.stderr)
        return 2


# !SECTION
