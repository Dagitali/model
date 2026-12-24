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
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Database, close, parse
from modellang_core.benchmark import measure
from modellang_core.inference import extend
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROUTES = Path('examples/database/routes.model')
EXTENDED = ROUTES.with_name('extended.model')
Q = 'SELECT ?end FROM Routes WHERE A direct+ ?end'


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
        self.first = self.db.load(ROUTES.read_text())

    def test_persistent(self: Self) -> None:
        """Reopen stored ontology snapshots."""
        with Database(self.file) as other:
            assert other.query(Q)['rows'] == [['Routes.B'], ['Routes.C']]
            with self.db.transaction():
                self.db.load(EXTENDED.read_text())
                assert other.query(Q)['version'] == 1
                assert self.db.query(Q)['version'] == 2
            assert other.query(Q)['version'] == 2

    def test_increment(self: Self) -> None:
        """Extend an existing closure incrementally."""
        r = self.db.load(EXTENDED.read_text())
        assert (r['mode'], r['processed']) == ('incremental', 4)
        assert self.db.query(Q) == self.db.query(Q.replace('direct+', 'reachable'))
        assert self.db.load(EXTENDED.read_text())['processed'] == 0
        assert self.db.load(ROUTES.read_text())['mode'] == 'rebuild'
        assert ['Routes.D'] not in self.db.query(Q)['rows']

    def test_rule_change(self: Self) -> None:
        """Recompute consequences after changing a rule."""
        src = ROUTES.read_text().replace('  onward:', '  # onward:')
        assert self.db.load(src)['mode'] == 'rebuild'
        assert self.db.query(Q.replace('direct+', 'reachable'))['rows'] == [
            ['Routes.B'],
        ]

    def test_history(self: Self) -> None:
        """Inspect earlier revisions."""
        self.db.load(EXTENDED.read_text())
        rows = self.db.query(Q.replace(' WHERE', ' AS OF 1 WHERE'))
        assert rows == self.db.query(Q, at=self.first['created'])
        restored = self.db.revert('Routes', 1)
        assert restored['version'] == 3
        assert self.db.query(Q)['rows'] == rows['rows']
        assert len(self.db.query(Q, at=2)['rows']) == 3
        assert len(self.db.history('Routes')) == 3
        with pytest.raises(ValueError):
            self.db.revert('Routes', 99)

    def test_rollback(self: Self) -> None:
        """Restore state after a failed transaction."""
        with pytest.raises(ValueError):
            with self.db.transaction():
                self.db.load(EXTENDED.read_text())
                self.db.load('invalid')
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED.read_text())
        assert len(self.db.history()) == 1

    def test_cycle(self: Self) -> None:
        """Handle cyclic derivations."""
        self.db.load(ROUTES.read_text().replace('rules:', '  - C direct A\nrules:'))
        assert self.db.query(Q)['rows'] == [['Routes.A'], ['Routes.B'], ['Routes.C']]
        assert self.db.query('SELECT COUNT(*) FROM Routes WHERE ?x direct+ ?x')[
            'rows'
        ] == [[3]]

    def test_planner(self: Self) -> None:
        """Inspect query plan selection."""
        report = self.db.query(
            'SELECT ?x FROM Routes WHERE ?x is_a Stop AND ?x direct C',
            plan=True,
        )
        assert report['patterns'][0][0] == 'Routes.direct'
        assert any('SEARCH' in row for row in report['plan'])
        assert 'Routes.C' not in report['sql']
        assert 'Routes.C' in report['parameters'].values()

    def test_queries(self: Self) -> None:
        """Check projected database results."""
        query = 'select ?a, ?c from Routes where ?a direct ?b and ?b direct ?c'
        assert self.db.query(query)['rows'] == [['Routes.A', 'Routes.C']]
        assert self.db.query(Q + ' ORDER BY ?end DESC LIMIT 1;')['rows'] == [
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
            Q + '; DROP TABLE edges',
            Q.replace('?end FROM', '?z FROM'),
            Q + ' LIMIT 0',
            Q.replace('direct+', 'unknown+'),
            Q + ' ORDER BY ?missing',
            Q.replace('Routes', 'Bogus'),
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
        self.db.load(file.read_text(), file)
        assert self.db.query('SELECT ?x FROM Gallery WHERE ?x is_a geo.Rhombus')[
            'rows'
        ] == [['Gallery.S']]
        assert 'Geo' in self.db.export('Gallery', fmt='json')['modules']

    def test_explanation(self: Self) -> None:
        """Trace the support for a stored conclusion."""
        self.db.load(Path('examples/interop/geometry.model').read_text())
        proof = self.db.why('Geometry', 'S has_a sides 4')
        assert proof[-1]['atom'][-1] == '4'
        assert 'Geometry.drawing' in proof[0]['evidence']
        with pytest.raises(ValueError):
            self.db.why('Geometry', 'S has_a sides 6')

    def test_uncertainty(self: Self) -> None:
        """Retain uncertainty in stored results."""
        self.db.load(Path('examples/semantics/campus.model').read_text())
        assert self.db.query('SELECT ?x FROM Example WHERE ?x is_a Teacher')[
            'rows'
        ] == [['Example.Ada']]
        assert json.loads(self.db.export('Example', fmt='ir'))['uncertain']

    def test_cli(self: Self) -> None:
        """Run database commands."""
        file = str(self.file)

        def cli(
            op: str,
            *args: str,
        ) -> tuple[int, str, str]:
            """
            Run a database operation and capture status and both streams.

            Parameters
            ----------
            op : str
                Operation or operator to apply.
            *args : str
                Operands in the order supplied by the caller.

            Returns
            -------
            tuple
                Exit status, standard output and diagnostics.
            """
            return invoke('db', op, file, *args)

        assert not json.loads(cli('import', str(EXTENDED), '--dry-run')[1])['committed']
        assert cli('import', str(EXTENDED), file + '.missing')[0] == 2
        assert len(self.db.history()) == 1
        assert cli('export', 'Routes')[1] == ROUTES.read_text()
        assert cli('import', str(EXTENDED))[0] == 0
        assert cli('query', Q)[0] == 0
        assert cli('why', 'Routes', 'A reachable D')[0] == 0
        assert cli('plan', Q)[0] == 0
        assert cli('revert', 'Routes', '--at', '1')[0] == 0

    def test_benchmark(self: Self) -> None:
        """Cross-check the database benchmark."""
        stats = measure(10, 2)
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
                _, facts, rules, _ = parse(p.read_text(), p)
                assert set(extend(facts, rules)[0]) == set(close(facts, rules)[0])
        rng = random.Random(14)
        _, _, rules, _ = parse(ROUTES.read_text())
        previous = None
        facts = {}
        for _ in range(30):
            facts['Routes.direct', str(rng.randrange(7)), str(rng.randrange(7))] = (
                'input'
            )
            previous, _ = extend(facts, rules, previous)
            assert set(previous) == set(close(facts, rules)[0])

    def test_shared_storage(self: Self) -> None:
        """Share unchanged data across revisions."""
        self.db.load(EXTENDED.read_text())
        assert self.db.storage('Routes')['written_edges'] == 4
        assert self.db.storage('Routes')['shared_edges'] == 9
        self.db.load(EXTENDED.read_text())
        assert self.db.storage('Routes')['written_edges'] == 0
        self.db.revert('Routes', 1)
        assert self.db.storage('Routes')['written_edges'] == 0
        self.db.load(EXTENDED.read_text())
        assert self.db.why('Routes', 'A reachable D') == self.db.why(
            'Routes',
            'A reachable D',
            2,
        )
        assert len(self.db.export('Routes', fmt='json')['edges']) == 13

    def test_promote(self: Self) -> None:
        """Check promotion of a stored snapshot."""
        self.db.load(ROUTES.read_text().replace('rules:', '  - A reachable C\nrules:'))
        assert self.db.why('Routes', 'A reachable C')[-1]['asserted']
        assert not self.db.why('Routes', 'A reachable C', 1)[-1]['asserted']

    def test_cache_after_rollback(self: Self) -> None:
        """Invalidate cached results on rollback."""
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED.read_text())
        self.db.load(ROUTES.read_text())
        assert len(self.db.query(Q)['rows']) == 2
        assert self.db.storage('Routes')['logical_edges'] == 9

    def test_other_writer(self: Self) -> None:
        """Observe updates from another connection."""
        with Database(self.file) as other:
            other.load(EXTENDED.read_text())
        self.db.load(EXTENDED.read_text())
        assert self.db.storage('Routes')['shared_edges'] == 13
        assert len(self.db.query(Q)['rows']) == 3

    def test_invalidated_proof(self: Self) -> None:
        """Recheck proofs invalidated by edits."""
        with Database(self.file) as other:
            other.conn.execute("UPDATE edges SET reason='bogus' WHERE asserted=0")
        with pytest.raises(ValueError):
            self.db.load(EXTENDED.read_text())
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
        shutil.copyfile(ROUTES.with_name('routes.modeldb'), legacy)
        with Database(legacy) as old:
            assert old.schema == 1
            old.revert('Routes', 1)
            old.load(EXTENDED.read_text())
            assert len(old.query(Q)['rows']) == 3
            assert old.storage('Routes')['written_edges'] == 13


# !SECTION
