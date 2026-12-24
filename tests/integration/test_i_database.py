"""
:mod:`tests.integration.test_i_database` module.

Test persistent snapshots and incremental inference.

Notes
-----
Compare results across revisions, rollbacks and query plans.
"""

import json
import random
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Self, cast

import pytest

from modellang_core import Database, close, parse
from modellang_core.inference import extend
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROUTES_PATH = Path('examples/database/routes.model')
EXTENDED_PATH = ROUTES_PATH.with_name('extended.model')
ROUTES = ROUTES_PATH.read_text(encoding='utf-8')
EXTENDED = EXTENDED_PATH.read_text(encoding='utf-8')
ROUTE_QUERY = 'SELECT ?end FROM Routes WHERE A direct+ ?end'


# !SECTION


# SECTION: TESTS


class TestDatabase:
    """Exercise persistent snapshots and incremental inference."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        request: pytest.FixtureRequest,
        tmp_path: Path,
    ) -> None:
        """
        Prepare a temporary store for snapshot operations.

        Parameters
        ----------
        request : pytest.FixtureRequest
            Register database cleanup before loading examples.
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.file = tmp_path / 'knowledge base.modeldb'
        self.db = Database(self.file, create=True)
        request.addfinalizer(self.db.close)
        self.first = self.db.load(ROUTES)

    def test_persistent(self: Self) -> None:
        """Reopen stored ontology snapshots."""
        with Database(self.file) as other:
            assert other.query(ROUTE_QUERY)['rows'] == [['Routes.B'], ['Routes.C']]
            with self.db.transaction():
                self.db.load(EXTENDED)
                assert other.query(ROUTE_QUERY)['version'] == 1
                assert self.db.query(ROUTE_QUERY)['version'] == 2
            assert other.query(ROUTE_QUERY)['version'] == 2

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

    def test_rule_change(self: Self) -> None:
        """Recompute consequences after changing a rule."""
        src = ROUTES.replace('  onward:', '  # onward:')
        assert self.db.load(src)['mode'] == 'rebuild'
        assert self.db.query(ROUTE_QUERY.replace('direct+', 'reachable'))['rows'] == [
            ['Routes.B'],
        ]

    def test_history(self: Self) -> None:
        """Inspect earlier revisions."""
        self.db.load(EXTENDED)
        rows = self.db.query(ROUTE_QUERY.replace(' WHERE', ' AS OF 1 WHERE'))
        created = self.first['created']
        assert isinstance(created, (int, str))
        assert rows == self.db.query(ROUTE_QUERY, at=created)
        restored = self.db.revert('Routes', 1)
        assert restored['version'] == 3
        assert self.db.query(ROUTE_QUERY)['rows'] == rows['rows']
        previous_rows = self.db.query(ROUTE_QUERY, at=2)['rows']
        assert isinstance(previous_rows, list)
        assert len(previous_rows) == 3
        assert len(self.db.history('Routes')) == 3
        with pytest.raises(ValueError):
            self.db.revert('Routes', 99)

    def test_rollback(self: Self) -> None:
        """Restore state after a failed transaction."""
        with pytest.raises(ValueError):
            with self.db.transaction():
                self.db.load(EXTENDED)
                self.db.load('invalid')
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED)
        assert len(self.db.history()) == 1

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

    def test_planner(self: Self) -> None:
        """Inspect query plan selection."""
        report = self.db.query(
            'SELECT ?x FROM Routes WHERE ?x is_a Stop AND ?x direct C',
            plan=True,
        )
        assert isinstance(report, dict)
        patterns = report['patterns']
        assert isinstance(patterns, list)
        assert isinstance(patterns[0], tuple)
        assert patterns[0][0] == 'Routes.direct'
        plan = report['plan']
        assert isinstance(plan, list)
        assert any('SEARCH' in row for row in plan)
        sql = report['sql']
        assert isinstance(sql, str)
        assert 'Routes.C' not in sql
        parameters = report['parameters']
        assert isinstance(parameters, dict)
        assert 'Routes.C' in parameters.values()

    def test_queries(self: Self) -> None:
        """Check projected database results."""
        query = 'select ?a, ?c from Routes where ?a direct ?b and ?b direct ?c'
        assert self.db.query(query)['rows'] == [['Routes.A', 'Routes.C']]
        assert self.db.query(ROUTE_QUERY + ' ORDER BY ?end DESC LIMIT 1;')['rows'] == [
            ['Routes.C'],
        ]
        assert self.db.query('SELECT * FROM Routes WHERE A is_a ?type')['rows'] == [
            ['Routes.Stop'],
        ]
        assert self.db.query('SELECT COUNT(*) FROM Routes WHERE ?a direct+ ?b')[
            'rows'
        ] == [[3]]

    def test_invalid(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject invalid database operations.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for text in [
            'DELETE FROM edges',
            ROUTE_QUERY + '; DROP TABLE edges',
            ROUTE_QUERY.replace('?end FROM', '?z FROM'),
            ROUTE_QUERY + ' LIMIT 0',
            ROUTE_QUERY.replace('direct+', 'unknown+'),
            ROUTE_QUERY + ' ORDER BY ?missing',
            ROUTE_QUERY.replace('Routes', 'Bogus'),
        ]:
            with subtests.test(text=text), pytest.raises(ValueError):
                self.db.query(text)
        assert len(self.db.history()) == 1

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

    def test_alias_and_sources(self: Self) -> None:
        """Preserve import aliases and source text."""
        file = Path('examples/modules/gallery.model')
        self.db.load(file.read_text(encoding='utf-8'), file)
        assert self.db.query('SELECT ?x FROM Gallery WHERE ?x is_a geo.Rhombus')[
            'rows'
        ] == [['Gallery.S']]
        exported = self.db.export('Gallery', fmt='json')
        assert isinstance(exported, dict)
        modules = exported['modules']
        assert isinstance(modules, dict)
        assert 'Geo' in modules

    def test_explanation(self: Self) -> None:
        """Trace the support for a stored conclusion."""
        self.db.load(
            Path('examples/interop/geometry.model').read_text(encoding='utf-8'),
        )
        proof = self.db.why('Geometry', 'S has_a sides 4')
        assert proof[-1]['atom'][-1] == '4'
        evidence = proof[0]['evidence']
        assert isinstance(evidence, dict)
        assert 'Geometry.drawing' in evidence
        with pytest.raises(ValueError):
            self.db.why('Geometry', 'S has_a sides 6')

    def test_uncertainty(self: Self) -> None:
        """Retain uncertainty in stored results."""
        self.db.load(
            Path('examples/semantics/campus.model').read_text(encoding='utf-8'),
        )
        assert self.db.query('SELECT ?x FROM Example WHERE ?x is_a Teacher')[
            'rows'
        ] == [['Example.Ada']]
        exported = self.db.export('Example', fmt='ir')
        assert isinstance(exported, str)
        assert json.loads(exported)['uncertain']

    def test_cli(self: Self) -> None:
        """Run database commands."""
        path = self.file
        args = ('db', 'import', path, EXTENDED_PATH)
        code, output, error = invoke(*args, '--dry-run')
        assert code == 0, error
        assert not json.loads(output)['committed']
        assert invoke(*args, path.with_suffix('.missing'))[0] == 2
        code, history, error = invoke('db', 'history', path)
        assert code == 0, error
        revisions = self.db.history()
        assert json.loads(history) == revisions
        assert len(revisions) == 1
        code, storage, error = invoke('db', 'storage', path, 'Routes')
        assert code == 0, error
        assert json.loads(storage) == self.db.storage('Routes')
        assert invoke('db', 'export', path, 'Routes') == (
            0,
            ROUTES,
            '',
        )
        assert invoke(*args)[0] == 0
        assert invoke('db', 'query', path, ROUTE_QUERY)[0] == 0
        assert invoke('db', 'why', path, 'Routes', 'A reachable D')[0] == 0
        assert invoke('db', 'plan', path, ROUTE_QUERY)[0] == 0
        assert invoke('db', 'revert', path, 'Routes', '--at', '1')[0] == 0

    @pytest.mark.parametrize('report', ['search', 'analogy', 'citations', 'induction'])
    def test_missing_report(
        self: Self,
        report: str,
    ) -> None:
        """
        Diagnose reports unavailable in the route snapshot.

        Parameters
        ----------
        report : str
            Database command for the requested report.
        """
        code, output, error = invoke('db', report, self.file, 'Routes')
        assert (code, output) == (2, '')
        assert error.startswith(f'model db {report}: no ')
        assert 'Routes' in error

    def test_cli_snapshots(self: Self) -> None:
        """Preserve query results through CLI backup, restore and migration."""
        source = self.file.with_suffix('.new.modeldb')
        code, output, error = invoke('db', 'init', str(source))
        assert code == 0, error
        assert json.loads(output) == {'created': str(source)}
        assert invoke('db', 'import', source, ROUTES_PATH)[0] == 0
        expected = self.db.query(ROUTE_QUERY)['rows']
        for operation in ('backup', 'restore', 'migrate'):
            destination = self.file.with_suffix(f'.{operation}.modeldb')
            code, _, error = invoke('db', operation, source, destination)
            assert code == 0, error
            with Database(destination) as snapshot:
                assert snapshot.query(ROUTE_QUERY)['rows'] == expected
            source = destination

    def test_benchmark(self: Self) -> None:
        """Cross-check the database benchmark."""
        code, output, error = invoke(
            'db',
            'benchmark',
            '--nodes',
            '10',
            '--repeat',
            '2',
        )
        assert code == 0, error
        stats = json.loads(output)
        assert stats['derived'] == 45
        assert stats['incremental_processed'] < stats['rebuild_processed']

    def test_differential(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Compare incremental and full inference.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for p in Path('examples').rglob('*.model'):
            with subtests.test(file=p):
                _, facts, rules, _ = parse(p.read_text(encoding='utf-8'), p)
                assert set(extend(facts, rules)[0]) == set(close(facts, rules)[0])
        rng = random.Random(14)
        _, _, rules, _ = parse(ROUTES)
        previous = None
        facts = {}
        for _ in range(30):
            facts['Routes.direct', str(rng.randrange(7)), str(rng.randrange(7))] = (
                'input'
            )
            previous, _ = cast(Callable[..., tuple[dict, object]], extend)(
                facts,
                rules,
                previous,
            )
            assert set(previous) == set(close(facts, rules)[0])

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

    def test_promote(self: Self) -> None:
        """Check promotion of a stored snapshot."""
        self.db.load(ROUTES.replace('rules:', '  - A reachable C\nrules:'))
        assert self.db.why('Routes', 'A reachable C')[-1]['asserted']
        assert not self.db.why('Routes', 'A reachable C', 1)[-1]['asserted']

    def test_cache_after_rollback(self: Self) -> None:
        """Invalidate cached results on rollback."""
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED)
        self.db.load(ROUTES)
        assert len(self.db.query(ROUTE_QUERY)['rows']) == 2
        assert self.db.storage('Routes')['logical_edges'] == 9

    def test_other_writer(self: Self) -> None:
        """Observe updates from another connection."""
        with Database(self.file) as other:
            other.load(EXTENDED)
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['shared_edges'] == 13
        assert len(self.db.query(ROUTE_QUERY)['rows']) == 3

    def test_invalidated_proof(self: Self) -> None:
        """Recheck proofs invalidated by edits."""
        with Database(self.file) as other:
            other.conn.execute("UPDATE edges SET reason='bogus' WHERE asserted=0")
        with pytest.raises(ValueError):
            self.db.load(EXTENDED)
        assert len(self.db.history()) == 1

    def test_checkpoint(self: Self) -> None:
        """Check persistence across checkpoints."""
        from modellang_core.benchmark import chain

        for n in range(2, 37):
            self.db.load(chain(n))
            stats = self.db.storage('Chain')
            assert stats['segments'] <= 32
            assert stats['logical_edges'] == len(
                self.db.proof(self.db.revision('Chain')['id']),
            )
        for n in (2, 33, 34, 36):
            assert (
                len(
                    self.db.query('SELECT ?v FROM Chain WHERE N0 path ?v', at=n - 1)[
                        'rows'
                    ],
                )
                == n - 1
            )

    def test_old_format(self: Self) -> None:
        """Check compatibility with earlier storage layouts."""
        import shutil

        legacy = self.file.with_name('legacy.modeldb')
        shutil.copyfile(ROUTES_PATH.with_suffix('.modeldb'), legacy)
        with Database(legacy) as old:
            assert old.schema == 1
            old.revert('Routes', 1)
            old.load(EXTENDED)
            assert len(old.query(ROUTE_QUERY)['rows']) == 3
            assert old.storage('Routes')['written_edges'] == 13


# !SECTION
