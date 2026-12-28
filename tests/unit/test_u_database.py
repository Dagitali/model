"""
:mod:`tests.unit.test_u_database` module.

Test transaction rollback, connection reuse, and failed backup cleanup.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.database import Database

# SECTION: TESTS


class TestRevisionSelection:
    """Check version boundaries before binding SQLite parameters."""

    @pytest.mark.parametrize(
        ('revision', 'message'),
        [
            (0, 'unknown ontology or revision: Demo 0'),
            (-1, 'nonnegative revision'),
            (True, 'expected a revision number'),
            ('-1', 'expected a revision number'),
            ('2026-12-21T03:17:27', 'time requires a UTC offset'),
            ('2026-12-21T03:17:27+01:90', 'invalid UTC offset'),
            ('2026-12-21T03:17:27-0060', 'invalid UTC offset'),
            ('2026-12-21T03:17:27+00:00:60', 'invalid UTC offset'),
            ('0001-01-01T00:00:00+01:00', 'outside the supported UTC calendar'),
            ('9999-12-31T23:59:59-01:00', 'outside the supported UTC calendar'),
            pytest.param(
                '9' * 5000,
                'revision exceeds SQLite integer range',
                id='long',
            ),
            (2**63 - 1, f'unknown ontology or revision: Demo {2**63 - 1}'),
            (2**63, 'revision exceeds SQLite integer range'),
            (str(2**63), 'revision exceeds SQLite integer range'),
        ],
    )
    def test_invalid_revision(
        self: Self,
        revision: int | str,
        message: str,
    ) -> None:
        """
        Preserve the requested version in lookup and range diagnostics.

        Parameters
        ----------
        revision : int or str
            Missing revision, invalid selector, or out-of-range timestamp.
        message : str
            Expected validation diagnostic.
        """
        with Database(':memory:') as db, pytest.raises(ValueError, match=message):
            db.revision('Demo', revision)


class TestDatabaseTransactions:
    """Exercise database transactions."""

    def test_backup_retry(
        self: Self,
        orphaned_database: Database,
        tmp_path: Path,
    ) -> None:
        """
        Remove an invalid backup so a repaired store can reuse the path.

        Parameters
        ----------
        orphaned_database : Database
            Store with a missing parent row.
        tmp_path : Path
            Isolated destination directory.
        """
        path = tmp_path / 'backup.modeldb'
        with pytest.raises(
            ValueError,
            match='database integrity check failed',
        ):
            orphaned_database.backup(path)
        assert not path.exists()

        orphaned_database.conn.execute('INSERT INTO parent VALUES (1)')
        orphaned_database.backup(path)
        with Database(path) as restored:
            assert restored.conn.execute('PRAGMA foreign_key_check').fetchall() == []
            assert (
                restored.conn.execute('SELECT parent_id FROM child').fetchone()[0] == 1
            )

    def test_invalid_report(self: Self) -> None:
        """Reject a stored array where a revision requires an object."""
        with Database(':memory:') as db:
            db.load('ontology: Demo\nversion: 1\n')
            db.conn.execute("UPDATE revisions SET ir = '[]'")
            with pytest.raises(ValueError, match='invalid revision ir'):
                db.induction('Demo')

    def test_revision_summary(self: Self) -> None:
        """Return the same summary for load, lookup, revert, and history."""
        with Database(':memory:') as db:
            first = db.load('ontology: Demo\nversion: 1\n')
            second = db.revert('Demo', 1)
            assert first == db.revision('Demo', 1)
            assert second == db.revision('Demo')
            assert db.history('Demo') == [first, second]
            assert second['id'] != first['id']
            assert second['version'] == first['version'] + 1

    def test_rollback(self: Self) -> None:
        """Discard a failed transaction without closing the database."""
        with Database(':memory:') as db:
            with pytest.raises(ValueError, match='nested transactions'):
                with db.transaction():
                    db.load('ontology: Example\nversion: 1\n')
                    with db.transaction():
                        pytest.fail('Nested transaction unexpectedly opened')
            assert not db.history()
            db.load('ontology: Retry\nversion: 1\n')
            assert len(db.history()) == 1


# !SECTION
