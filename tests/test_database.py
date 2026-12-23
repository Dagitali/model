"""
:mod:`tests.test_database` module.

Test persistent snapshots and incremental inference.

Notes
-----
Compare results across revisions, rollbacks and query plans.
"""

import json
import random
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Database, close, parse
from modellang_core.benchmark import measure
from modellang_core.inference import extend
from tests.test_release import invoke

# SECTION: CONSTANTS


ROUTES = Path('examples/database/routes.model')
EXTENDED = ROUTES.with_name('extended.model')
Q = 'SELECT ?end FROM Routes WHERE A direct+ ?end'


# !SECTION


# SECTION: TESTS


class DatabaseTests(TestCase):
    """Exercise persistent snapshots and incremental inference."""

    def setUp(self):
        """Prepare a temporary store for snapshot operations."""
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'knowledge base.modeldb'
        self.db = Database(self.file, create=True)
        self.addCleanup(self.db.close)
        self.first = self.db.load(ROUTES.read_text())

    def test_persistent(self):
        """Reopen stored ontology snapshots."""
        with Database(self.file) as other:
            self.assertEqual(other.query(Q)['rows'], [['Routes.B'], ['Routes.C']])
            with self.db.transaction():
                self.db.load(EXTENDED.read_text())
                self.assertEqual(other.query(Q)['version'], 1)
                self.assertEqual(self.db.query(Q)['version'], 2)
            self.assertEqual(other.query(Q)['version'], 2)

    def test_increment(self):
        """Extend an existing closure incrementally."""
        r = self.db.load(EXTENDED.read_text())
        self.assertEqual((r['mode'], r['processed']), ('incremental', 4))
        self.assertEqual(
            self.db.query(Q),
            self.db.query(Q.replace('direct+', 'reachable')),
        )
        self.assertEqual(self.db.load(EXTENDED.read_text())['processed'], 0)
        self.assertEqual(self.db.load(ROUTES.read_text())['mode'], 'rebuild')
        self.assertNotIn(['Routes.D'], self.db.query(Q)['rows'])

    def test_rule_change(self):
        """Recompute consequences after changing a rule."""
        src = ROUTES.read_text().replace('  onward:', '  # onward:')
        self.assertEqual(self.db.load(src)['mode'], 'rebuild')
        self.assertEqual(
            self.db.query(Q.replace('direct+', 'reachable'))['rows'],
            [['Routes.B']],
        )

    def test_history(self):
        """Inspect earlier revisions."""
        self.db.load(EXTENDED.read_text())
        rows = self.db.query(Q.replace(' WHERE', ' AS OF 1 WHERE'))
        self.assertEqual(rows, self.db.query(Q, at=self.first['created']))
        restored = self.db.revert('Routes', 1)
        self.assertEqual(restored['version'], 3)
        self.assertEqual(self.db.query(Q)['rows'], rows['rows'])
        self.assertEqual(len(self.db.query(Q, at=2)['rows']), 3)
        self.assertEqual(len(self.db.history('Routes')), 3)
        with self.assertRaises(ValueError):
            self.db.revert('Routes', 99)

    def test_rollback(self):
        """Restore state after a failed transaction."""
        with self.assertRaises(ValueError):
            with self.db.transaction():
                self.db.load(EXTENDED.read_text())
                self.db.load('invalid')
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED.read_text())
        self.assertEqual(len(self.db.history()), 1)

    def test_cycle(self):
        """Handle cyclic derivations."""
        self.db.load(ROUTES.read_text().replace('rules:', '  - C direct A\nrules:'))
        self.assertEqual(
            self.db.query(Q)['rows'],
            [['Routes.A'], ['Routes.B'], ['Routes.C']],
        )
        self.assertEqual(
            self.db.query('SELECT COUNT(*) FROM Routes WHERE ?x direct+ ?x')['rows'],
            [[3]],
        )

    def test_planner(self):
        """Inspect query plan selection."""
        report = self.db.query(
            'SELECT ?x FROM Routes WHERE ?x is_a Stop AND ?x direct C',
            plan=True,
        )
        self.assertEqual(report['patterns'][0][0], 'Routes.direct')
        self.assertTrue(any('SEARCH' in row for row in report['plan']))
        self.assertNotIn('Routes.C', report['sql'])
        self.assertIn('Routes.C', report['parameters'].values())

    def test_queries(self):
        """Check projected database results."""
        query = 'select ?a, ?c from Routes where ?a direct ?b and ?b direct ?c'
        self.assertEqual(self.db.query(query)['rows'], [['Routes.A', 'Routes.C']])
        self.assertEqual(
            self.db.query(Q + ' ORDER BY ?end DESC LIMIT 1;')['rows'],
            [['Routes.C']],
        )
        self.assertEqual(
            self.db.query('SELECT * FROM Routes WHERE A is_a ?type')['rows'],
            [['Routes.Stop']],
        )
        self.assertEqual(
            self.db.query('SELECT COUNT(*) FROM Routes WHERE ?a direct+ ?b')['rows'],
            [[3]],
        )

    def test_invalid(self):
        """Reject invalid database operations."""
        for text in [
            'DELETE FROM edges',
            Q + '; DROP TABLE edges',
            Q.replace('?end FROM', '?z FROM'),
            Q + ' LIMIT 0',
            Q.replace('direct+', 'unknown+'),
            Q + ' ORDER BY ?missing',
            Q.replace('Routes', 'Bogus'),
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.db.query(text)
        self.assertEqual(len(self.db.history()), 1)

    def test_backup(self):
        """Read back a snapshot backup."""
        dest = self.file.with_suffix('.copy')
        self.db.backup(dest)
        with Database(dest) as clone:
            self.assertEqual(
                clone.export('Routes', fmt='json'),
                self.db.export(
                    'Routes',
                    fmt='json',
                ),
            )
        with self.assertRaises(FileExistsError):
            self.db.backup(dest)
        with self.assertRaises(FileExistsError):
            Database(self.file, create=True)
        invalid = dest.with_suffix('.invalid')
        sqlite3.connect(invalid).close()
        with self.assertRaises(ValueError):
            Database(invalid)

    def test_alias_and_sources(self):
        """Preserve import aliases and source text."""
        file = Path('examples/modules/gallery.model')
        self.db.load(file.read_text(), file)
        self.assertEqual(
            self.db.query('SELECT ?x FROM Gallery WHERE ?x is_a geo.Rhombus')['rows'],
            [['Gallery.S']],
        )
        self.assertIn('Geo', self.db.export('Gallery', fmt='json')['modules'])

    def test_explanation(self):
        """Trace the support for a stored conclusion."""
        self.db.load(Path('examples/interop/geometry.model').read_text())
        proof = self.db.why('Geometry', 'S has_a sides 4')
        self.assertEqual(proof[-1]['atom'][-1], '4')
        self.assertIn('Geometry.drawing', proof[0]['evidence'])
        with self.assertRaises(ValueError):
            self.db.why('Geometry', 'S has_a sides 6')

    def test_uncertainty(self):
        """Retain uncertainty in stored results."""
        self.db.load(Path('examples/semantics/campus.model').read_text())
        self.assertEqual(
            self.db.query('SELECT ?x FROM Example WHERE ?x is_a Teacher')['rows'],
            [['Example.Ada']],
        )
        self.assertTrue(json.loads(self.db.export('Example', fmt='ir'))['uncertain'])

    def test_cli(self):
        """Run database commands."""
        file = str(self.file)

        def cli(op, *args):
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

        self.assertFalse(
            json.loads(cli('import', str(EXTENDED), '--dry-run')[1])['committed'],
        )
        self.assertEqual(cli('import', str(EXTENDED), file + '.missing')[0], 2)
        self.assertEqual(len(self.db.history()), 1)
        self.assertEqual(cli('export', 'Routes')[1], ROUTES.read_text())
        self.assertEqual(cli('import', str(EXTENDED))[0], 0)
        self.assertEqual(cli('query', Q)[0], 0)
        self.assertEqual(cli('why', 'Routes', 'A reachable D')[0], 0)
        self.assertEqual(cli('plan', Q)[0], 0)
        self.assertEqual(cli('revert', 'Routes', '--at', '1')[0], 0)

    def test_benchmark(self):
        """Cross-check the database benchmark."""
        stats = measure(10, 2)
        self.assertEqual(stats['derived'], 45)
        self.assertLess(stats['incremental_processed'], stats['rebuild_processed'])

    def test_differential(self):
        """Compare incremental and full inference."""
        for p in Path('examples').rglob('*.model'):
            with self.subTest(file=p):
                _, facts, rules, _ = parse(p.read_text(), p)
                self.assertEqual(
                    set(extend(facts, rules)[0]),
                    set(close(facts, rules)[0]),
                )
        rng = random.Random(14)
        _, _, rules, _ = parse(ROUTES.read_text())
        previous = None
        facts = {}
        for _ in range(30):
            facts['Routes.direct', str(rng.randrange(7)), str(rng.randrange(7))] = (
                'input'
            )
            previous, _ = extend(facts, rules, previous)
            self.assertEqual(set(previous), set(close(facts, rules)[0]))

    def test_shared_storage(self):
        """Share unchanged data across revisions."""
        self.db.load(EXTENDED.read_text())
        self.assertEqual(self.db.storage('Routes')['written_edges'], 4)
        self.assertEqual(self.db.storage('Routes')['shared_edges'], 9)
        self.db.load(EXTENDED.read_text())
        self.assertEqual(self.db.storage('Routes')['written_edges'], 0)
        self.db.revert('Routes', 1)
        self.assertEqual(self.db.storage('Routes')['written_edges'], 0)
        self.db.load(EXTENDED.read_text())
        self.assertEqual(
            self.db.why('Routes', 'A reachable D'),
            self.db.why('Routes', 'A reachable D', 2),
        )
        self.assertEqual(len(self.db.export('Routes', fmt='json')['edges']), 13)

    def test_promote(self):
        """Check promotion of a stored snapshot."""
        self.db.load(ROUTES.read_text().replace('rules:', '  - A reachable C\nrules:'))
        self.assertTrue(self.db.why('Routes', 'A reachable C')[-1]['asserted'])
        self.assertFalse(self.db.why('Routes', 'A reachable C', 1)[-1]['asserted'])

    def test_cache_after_rollback(self):
        """Invalidate cached results on rollback."""
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED.read_text())
        self.db.load(ROUTES.read_text())
        self.assertEqual(len(self.db.query(Q)['rows']), 2)
        self.assertEqual(self.db.storage('Routes')['logical_edges'], 9)

    def test_other_writer(self):
        """Observe updates from another connection."""
        with Database(self.file) as other:
            other.load(EXTENDED.read_text())
        self.db.load(EXTENDED.read_text())
        self.assertEqual(self.db.storage('Routes')['shared_edges'], 13)
        self.assertEqual(len(self.db.query(Q)['rows']), 3)

    def test_invalidated_proof(self):
        """Recheck proofs invalidated by edits."""
        with Database(self.file) as other:
            other.conn.execute("UPDATE edges SET reason='bogus' WHERE asserted=0")
        with self.assertRaises(ValueError):
            self.db.load(EXTENDED.read_text())
        self.assertEqual(len(self.db.history()), 1)

    def test_checkpoint(self):
        """Check persistence across checkpoints."""
        from modellang_core.benchmark import chain

        for n in range(2, 37):
            self.db.load(chain(n))
            stats = self.db.storage('Chain')
            self.assertLessEqual(stats['segments'], 32)
            self.assertEqual(
                stats['logical_edges'],
                len(self.db.proof(self.db.revision('Chain')['id'])),
            )
        for n in (2, 33, 34, 36):
            self.assertEqual(
                len(
                    self.db.query('SELECT ?v FROM Chain WHERE N0 path ?v', at=n - 1)[
                        'rows'
                    ],
                ),
                n - 1,
            )

    def test_old_format(self):
        """Check compatibility with earlier storage layouts."""
        import shutil

        legacy = self.file.with_name('legacy.modeldb')
        shutil.copyfile(ROUTES.with_name('routes.modeldb'), legacy)
        with Database(legacy) as old:
            self.assertEqual(old.schema, 1)
            old.revert('Routes', 1)
            old.load(EXTENDED.read_text())
            self.assertEqual(len(old.query(Q)['rows']), 3)
            self.assertEqual(old.storage('Routes')['written_edges'], 13)


# !SECTION
