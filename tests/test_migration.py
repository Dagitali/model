"""
:mod:`tests.test_migration` module.

Test database migration and failure recovery.

Notes
-----
Verify history and proofs and protect existing destination files.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from modellang_core import Database
from modellang_core.benchmark import chain
from tests.test_release import invoke

# SECTION: CONSTANTS


OLD = Path('examples/database/routes.modeldb')
Q = 'SELECT ?end FROM Routes WHERE A direct+ ?end'


# !SECTION


# SECTION: TESTS


class MigrationTests(TestCase):
    """Exercise database migration and failure recovery."""

    def setUp(self):
        """Prepare isolated files for migration checks."""
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / 'upgrade test.modeldb'
        self.file = self.root / 'old.modeldb'
        self.file.write_bytes(OLD.read_bytes())
        self.db = Database(self.file)
        self.addCleanup(self.db.close)

    def test_history_and_proofs(self):
        """Preserve revision history and proof evidence."""
        report = self.db.migrate(self.out)
        self.assertEqual((report['source_rows'], report['destination_rows']), (22, 13))
        self.assertEqual(self.file.read_bytes(), OLD.read_bytes())
        with Database(self.out) as upgraded:
            self.assertEqual(self.db.history(), upgraded.history())
            for r in self.db.history():
                v = r['version']
                self.assertEqual(
                    self.db.query(Q, at=v),
                    upgraded.query(Q, at=r['created']),
                )
                self.assertEqual(self.db.proof(r['id']), upgraded.proof(r['id']))
                for fmt in ('model', 'ir'):
                    self.assertEqual(
                        self.db.export('Routes', v, fmt),
                        upgraded.export('Routes', v, fmt),
                    )

                def steps(db, v=v):
                    """
                    Index stored proof steps by atom at a given revision.

                    Parameters
                    ----------
                    db : Database
                        Open database containing the requested revision.
                    v : int, optional
                        Stored revision to inspect.

                    Returns
                    -------
                    dict
                        Reason and parent atoms indexed by conclusion.
                    """
                    return {
                        s['atom']: (s['reason'], s['parents'])
                        for s in db.why('Routes', 'A reachable C', v)
                    }

                self.assertEqual(steps(self.db), steps(upgraded))
            upgraded.revert('Routes', 1)
            self.assertEqual(upgraded.query(Q)['rows'], self.db.query(Q, at=1)['rows'])

    def test_exact_cli(self):
        """Check migration output through the CLI."""
        code, out, *_ = invoke(
            'db',
            'migrate',
            str(self.file),
            str(self.out),
            '--keep-order',
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['reordered_revisions'], 0)
        with Database(self.out) as db:
            for v in (1, 2):
                self.assertEqual(
                    db.export('Routes', v, 'json'),
                    self.db.export('Routes', v, 'json'),
                )

    def test_multiple_scopes(self):
        """Preserve multiple reasoning scopes."""
        p = Path('examples/interop/geometry.model')
        self.db.load(p.read_text(), p)
        self.db.revert('Routes', 1)
        self.db.load(chain(5))
        self.db.load(chain(6))
        self.db.migrate(self.out)
        with Database(self.out) as upgraded:
            self.assertEqual(upgraded.history(), self.db.history())
            self.assertEqual(upgraded.storage('Routes')['written_edges'], 0)
            self.assertEqual(
                upgraded.why('Geometry', 'S has_a sides 4'),
                self.db.why('Geometry', 'S has_a sides 4'),
            )
            upgraded.migrate(self.root / 'repacked.modeldb')
            with Database(self.root / 'repacked.modeldb') as again:
                self.assertEqual(again.history(), upgraded.history())

    def test_refuse_overwrite(self):
        """Refuse to overwrite an existing destination."""
        self.out.write_text('existing')
        for path in (self.out, self.file):
            with self.assertRaises(FileExistsError):
                self.db.migrate(path)
        self.assertEqual(self.out.read_text(), 'existing')

    def test_publish_failure(self):
        """Isolate failures during final publication."""
        with patch('modellang_core.migration.os.link', side_effect=OSError('failed')):
            with self.assertRaises(OSError):
                self.db.migrate(self.out)
        self.assertEqual(list(self.root.iterdir()), [self.file])
        self.assertFalse(self.db.conn.in_transaction)

    def test_invalid_proof(self):
        """Reject invalid stored proofs."""
        self.db.conn.execute(
            "UPDATE edges SET reason='missing' WHERE asserted=0 AND revision=2",
        )
        with self.assertRaisesRegex(ValueError, 'Routes version 2'):
            self.db.migrate(self.out)
        self.assertFalse(self.out.exists())
        self.assertFalse(self.db.conn.in_transaction)

    def test_missing_step(self):
        """Detect a missing derivation step."""
        self.db.conn.execute('DELETE FROM edges WHERE revision=2 AND ordinal=12')
        with self.assertRaises(ValueError):
            self.db.migrate(self.out)
        self.assertFalse(self.out.exists())

    def test_active_transaction(self):
        """Guard against active transactions."""
        with self.db.transaction():
            with self.assertRaises(ValueError):
                self.db.migrate(self.out)
            self.assertTrue(self.db.conn.in_transaction)

    def test_empty(self):
        """Handle an empty store."""
        with Database(':memory:') as empty:
            self.assertEqual(empty.migrate(self.out)['revisions'], 0)
        with Database(self.out) as db:
            self.assertEqual(db.history(), [])


# !SECTION
