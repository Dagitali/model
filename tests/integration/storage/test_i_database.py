"""
:mod:`tests.integration.storage.test_i_database` module.

Test persistent snapshots and incremental inference.

Notes
-----
Compare results across revisions, rollbacks, and query plans.
"""

import json
import sqlite3
from hashlib import sha256
from typing import Self

import pytest

from modellang_core import Database
from modellang_core.kernel import digest
from modellang_core.language.provenance import manifest
from modellang_core.language.validation import checked_file
from modellang_core.verification.certificates import certificate
from tests import EXAMPLES
from tests.support import checked_field, routes
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.routes import EXTENDED, ROUTE_QUERY, ROUTES
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestDatabase(routes.RouteStoreSuite, SubtestSuite):
    """Exercise persistent snapshots and incremental inference."""

    def test_alias_and_sources(self: Self) -> None:
        """Preserve import aliases and source text."""
        file = EXAMPLES / 'modules/gallery.model'
        self.db.load(file.read_text(encoding='utf-8'), file)
        assert self.db.query('SELECT ?x FROM Gallery WHERE ?x is_a geo.Rhombus')[
            'rows'
        ] == [['Gallery.S']]
        exported = self.db.export('Gallery', fmt='json')
        assert isinstance(exported, dict)
        modules = checked_field(exported, 'modules', dict)
        program = checked_file(file)
        lock = manifest(program)
        assert certificate(program)['payload']['lock'] == digest(lock)
        assert list(modules) == list(lock['modules']) == ['Gallery', 'Geo', 'Catalog']
        for namespace, snapshot in modules.items():
            record = lock['modules'][namespace]
            assert record['imports'] == snapshot['imports']
            assert record['sha256'] == sha256(snapshot['source'].encode()).hexdigest()

    def test_backup(self: Self) -> None:
        """Read back a snapshot backup."""
        dest = self.file.with_suffix('.copy')
        self.db.backup(dest)
        with Database(dest) as clone:
            assert clone.export('Routes', fmt='json') == self.db.export(
                'Routes',
                fmt='json',
            )
        with pytest.raises(FileExistsError):
            self.db.backup(dest)
        with pytest.raises(FileExistsError):
            Database(self.file, create=True)
        invalid = dest.with_suffix('.invalid')
        sqlite3.connect(invalid).close()
        with pytest.raises(ValueError):
            Database(invalid)

    def test_cache_after_rollback(self: Self) -> None:
        """Invalidate cached results on rollback."""
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED)
        self.db.load(ROUTES)
        assert len(checked_field(self.db.query(ROUTE_QUERY), 'rows', list)) == 2
        assert self.db.storage('Routes')['logical_edges'] == 9

    def test_checkpoint(self: Self) -> None:
        """Check persistence across checkpoints."""
        for n in range(2, 37):
            self.db.load(routes.chain(n))
            stats = self.db.storage('Chain')
            assert checked_field(stats, 'segments', int) <= 32
            revision = checked_field(self.db.revision('Chain'), 'id', int)
            assert stats['logical_edges'] == len(self.db.proof(revision))
        self.db.migrate(self.out)
        query = 'SELECT ?v FROM Chain WHERE N0 path ?v'
        with Database(self.out) as migrated:
            for n in (2, 33, 34, 36):
                result = self.db.query(query, at=n - 1)
                assert len(checked_field(result, 'rows', list)) == n - 1
                assert migrated.query(query, at=n - 1) == result

    def test_cli(self: Self) -> None:
        """Run database commands."""
        path = self.file
        args = ('db', 'import', path, routes.EXTENDED_PATH)
        assert not invoke_json(dict, *args, '--dry-run')['committed']
        cli_error(*args, path.with_suffix('.missing'))
        revisions = self.db.history()
        assert invoke_json(list, 'db', 'history', path) == revisions
        assert len(revisions) == 1
        storage = invoke_json(dict, 'db', 'storage', path, 'Routes')
        assert storage == self.db.storage('Routes')
        assert cli_output('db', 'export', path, 'Routes') == ROUTES
        cli_output(*args)
        cli_output('db', 'query', path, ROUTE_QUERY)
        cli_output('db', 'why', path, 'Routes', 'A reachable D')
        cli_output('db', 'plan', path, ROUTE_QUERY)
        cli_output('db', 'revert', path, 'Routes', '--at', '1')

    def test_cli_snapshots(self: Self) -> None:
        """Keep query results through CLI backup, restore, and migration."""
        source = self.file.with_suffix('.new.modeldb')
        assert invoke_json(dict, 'db', 'init', source) == {'created': str(source)}
        cli_output('db', 'import', source, routes.ROUTES_PATH)
        expected = self.db.query(ROUTE_QUERY)['rows']
        for operation in ('backup', 'restore', 'migrate'):
            destination = self.file.with_suffix(f'.{operation}.modeldb')
            cli_output('db', operation, source, destination)
            with Database(destination) as snapshot:
                assert snapshot.query(ROUTE_QUERY)['rows'] == expected
            source = destination

    def test_cycle(self: Self) -> None:
        """Handle cyclic derivations."""
        self.db.load(ROUTES.replace('rules:', '  - C direct A\nrules:'))
        assert self.db.query(ROUTE_QUERY)['rows'] == [
            ['Routes.A'],
            ['Routes.B'],
            ['Routes.C'],
        ]
        assert self.db.query('SELECT COUNT(*) FROM Routes WHERE ?x direct+ ?x')[
            'rows'
        ] == [[3]]

    def test_increment(self: Self) -> None:
        """Extend an existing closure incrementally."""
        r = self.db.load(EXTENDED)
        assert (r['mode'], r['processed']) == ('incremental', 4)
        assert self.db.query(ROUTE_QUERY) == self.db.query(
            ROUTE_QUERY.replace('direct+', 'reachable'),
        )
        assert self.db.load(EXTENDED)['processed'] == 0
        assert self.db.load(ROUTES)['mode'] == 'rebuild'
        rows = self.db.query(ROUTE_QUERY)['rows']
        assert isinstance(rows, list)
        assert ['Routes.D'] not in rows

    def test_invalidated_proof(self: Self) -> None:
        """Recheck proofs invalidated by edits."""
        with Database(self.file) as other:
            other.conn.execute("UPDATE edges SET reason='bogus' WHERE asserted=0")
        with pytest.raises(ValueError):
            self.db.load(EXTENDED)
        assert len(self.db.history()) == 1

    def test_other_writer(self: Self) -> None:
        """Observe updates from another connection."""
        with Database(self.file) as other:
            other.load(EXTENDED)
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['shared_edges'] == 13
        assert len(checked_field(self.db.query(ROUTE_QUERY), 'rows', list)) == 3

    def test_persistent(self: Self) -> None:
        """Reopen stored ontology snapshots."""
        with Database(self.file) as other:
            assert other.query(ROUTE_QUERY)['rows'] == [['Routes.B'], ['Routes.C']]
            with self.db.transaction():
                self.db.load(EXTENDED)
                assert other.query(ROUTE_QUERY)['version'] == 1
                assert self.db.query(ROUTE_QUERY)['version'] == 2
            assert other.query(ROUTE_QUERY)['version'] == 2

    def test_promote(self: Self) -> None:
        """Check promotion of a stored snapshot."""
        self.db.load(ROUTES.replace('rules:', '  - A reachable C\nrules:'))
        assert self.db.why('Routes', 'A reachable C')[-1]['asserted']
        assert not self.db.why('Routes', 'A reachable C', 1)[-1]['asserted']

    def test_rollback(self: Self) -> None:
        """Restore state after a failed transaction."""
        with (
            pytest.raises(ValueError, match='line 1: expected key'),
            self.db.transaction(),
        ):
            self.db.load(EXTENDED)
            self.db.load('invalid')
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED)
        assert len(self.db.history()) == 1

    def test_rule_change(self: Self) -> None:
        """Recompute consequences after changing a rule."""
        src = ROUTES.replace('  onward:', '  # onward:')
        assert self.db.load(src)['mode'] == 'rebuild'
        assert self.db.query(ROUTE_QUERY.replace('direct+', 'reachable'))['rows'] == [
            ['Routes.B'],
        ]

    def test_shared_storage(self: Self) -> None:
        """Share unchanged data across revisions."""
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['written_edges'] == 4
        assert self.db.storage('Routes')['shared_edges'] == 9
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['written_edges'] == 0
        self.db.revert('Routes', 1)
        assert self.db.storage('Routes')['written_edges'] == 0
        self.db.load(EXTENDED)
        assert self.db.why('Routes', 'A reachable D') == self.db.why(
            'Routes',
            'A reachable D',
            2,
        )
        exported = self.db.export('Routes', fmt='json')
        assert isinstance(exported, dict)
        assert isinstance(exported['edges'], list)
        assert len(exported['edges']) == 13

    def test_uncertainty(self: Self) -> None:
        """Retain uncertainty in stored results."""
        self.db.load(
            (EXAMPLES / 'semantics/campus.model').read_text(encoding='utf-8'),
        )
        assert self.db.query('SELECT ?x FROM Example WHERE ?x is_a Teacher')[
            'rows'
        ] == [['Example.Ada']]
        exported = self.db.export('Example', fmt='ir')
        assert isinstance(exported, str)
        assert json.loads(exported)['uncertain']


# !SECTION
