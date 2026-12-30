"""
:mod:`tests.integration.storage.test_i_migration` module.

Test database migration and failure recovery.

Notes
-----
Verify history and proofs and protect existing destination files.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import Database
from modellang_core.logic.horn import Atom
from tests import EXAMPLES
from tests.support import checked_field, routes
from tests.support.cli import invoke_json

# SECTION: FUNCTIONS


def proof_steps(
    db: Database,
    version: int,
) -> dict[Atom, tuple[str, list[Atom]]]:
    """
    Index stored proof steps by atom at a given revision.

    Parameters
    ----------
    db : Database
        Open database containing the requested revision.
    version : int
        Stored revision to inspect.

    Returns
    -------
    dict
        Reason and parent atoms indexed by conclusion.
    """
    result = {}
    for step in db.why('Routes', 'A reachable C', version):
        atom = checked_field(step, 'atom', tuple)
        assert len(atom) == 3
        reason = checked_field(step, 'reason', str)
        parents = checked_field(step, 'parents', list)
        result[atom] = (reason, parents)
    return result


# !SECTION


# SECTION: TESTS


class TestBundledSnapshots:
    """Check migration across the shipped schema versions and domains."""

    @pytest.mark.parametrize(
        'snapshot',
        sorted(EXAMPLES.rglob('*.modeldb')),
        ids=lambda path: str(path.relative_to(EXAMPLES)),
    )
    def test_preserve_revisions(
        self: Self,
        snapshot: Path,
        tmp_path: Path,
    ) -> None:
        """
        Preserve every revision, exported payload, and ordered proof.

        Parameters
        ----------
        snapshot : Path
            Bundled SQLite database.
        tmp_path : Path
            Isolated directory for the migrated database.
        """
        destination = tmp_path / snapshot.name
        with Database(snapshot) as source:
            history = source.history()
            report = source.migrate(destination, keep_order=True)
            assert report['revisions'] == len(history)
            with Database(destination) as target:
                assert target.history() == history
                for row in history:
                    scope, version = row['scope'], row['version']
                    assert target.export(scope, version, 'json') == source.export(
                        scope,
                        version,
                        'json',
                    )
                    assert list(target.proof(row['id']).items()) == list(
                        source.proof(row['id']).items(),
                    )


class TestMigration(routes.RouteStoreSuite):
    """Exercise database migration and failure recovery."""

    snapshot = routes.ROUTES_PATH.with_suffix('.modeldb')

    def test_active_transaction(self: Self) -> None:
        """Guard against active transactions."""
        with self.db.transaction():
            with pytest.raises(ValueError, match='finish transaction before migration'):
                self.db.migrate(self.out)
            assert self.db.conn.in_transaction

    def test_empty(self: Self) -> None:
        """Handle an empty store."""
        with Database(':memory:') as empty:
            assert empty.migrate(self.out)['revisions'] == 0
        with Database(self.out) as db:
            assert db.history() == []

    def test_exact_cli(self: Self) -> None:
        """Check migration output through the CLI."""
        result = invoke_json(dict, 'db', 'migrate', self.file, self.out, '--keep-order')
        assert result['reordered_revisions'] == 0
        with Database(self.out) as db:
            for v in (1, 2):
                assert db.export('Routes', v, 'json') == self.db.export(
                    'Routes',
                    v,
                    'json',
                )

    def test_history_and_proofs(self: Self) -> None:
        """Preserve revision history and proof evidence."""
        report = self.db.migrate(self.out)
        assert (report['source_rows'], report['destination_rows']) == (22, 13)
        assert self.file.read_bytes() == self.snapshot.read_bytes()
        with Database(self.out) as upgraded:
            assert self.db.history() == upgraded.history()
            for row in self.db.history():
                version = checked_field(row, 'version', int)
                created = checked_field(row, 'created', str)
                revision = checked_field(row, 'id', int)
                assert self.db.query(routes.ROUTE_QUERY, at=version) == upgraded.query(
                    routes.ROUTE_QUERY,
                    at=created,
                )
                assert self.db.proof(revision) == upgraded.proof(revision)
                for fmt in ('model', 'ir'):
                    original = self.db.export('Routes', version, fmt)
                    assert original == upgraded.export('Routes', version, fmt)
                assert proof_steps(self.db, version) == proof_steps(upgraded, version)
            upgraded.revert('Routes', 1)
            assert (
                upgraded.query(routes.ROUTE_QUERY)['rows']
                == self.db.query(routes.ROUTE_QUERY, at=1)['rows']
            )

    def test_invalid_proof(self: Self) -> None:
        """Reject invalid stored proofs."""
        self.db.conn.execute(
            "UPDATE edges SET reason='missing' WHERE asserted=0 AND revision=2",
        )
        with pytest.raises(ValueError, match='Routes version 2'):
            self.db.migrate(self.out)
        assert not self.out.exists()
        assert not self.db.conn.in_transaction

    def test_missing_step(self: Self) -> None:
        """Detect a missing derivation step."""
        self.db.conn.execute('DELETE FROM edges WHERE revision=2 AND ordinal=12')
        with pytest.raises(
            ValueError,
            match='Routes version 2: invalid revision counts',
        ):
            self.db.migrate(self.out)
        assert not self.out.exists()
        assert not self.db.conn.in_transaction

    def test_multiple_scopes(self: Self) -> None:
        """Preserve multiple reasoning scopes."""
        p = EXAMPLES / 'interop/geometry.model'
        self.db.load(p.read_text(encoding='utf8'), p)
        self.db.revert('Routes', 1)
        for size in (5, 6):
            self.db.load(routes.chain(size))
        self.db.migrate(self.out)
        with Database(self.out) as upgraded:
            assert upgraded.history() == self.db.history()
            assert upgraded.storage('Routes')['written_edges'] == 0
            assert upgraded.why('Geometry', 'S has_a sides 4') == self.db.why(
                'Geometry',
                'S has_a sides 4',
            )
            upgraded.migrate(self.root / 'repacked.modeldb')
            with Database(self.root / 'repacked.modeldb') as again:
                assert again.history() == upgraded.history()

    def test_old_format(self: Self) -> None:
        """Check compatibility with earlier storage layouts."""
        assert self.db.schema == 1
        self.db.revert('Routes', 1)
        self.db.load(routes.EXTENDED)
        assert len(checked_field(self.db.query(routes.ROUTE_QUERY), 'rows', list)) == 3
        assert self.db.storage('Routes')['written_edges'] == 13

    def test_publish_failure(self: Self) -> None:
        """Isolate failures during final publication."""
        with (
            patch(
                'modellang_core.storage.migration.os.link',
                side_effect=OSError('failed'),
            ) as link,
            pytest.raises(OSError, match='failed'),
        ):
            self.db.migrate(self.out)
        link.assert_called_once()
        assert list(self.root.iterdir()) == [self.file]
        assert not self.db.conn.in_transaction

    def test_refuse_overwrite(self: Self) -> None:
        """Refuse to overwrite an existing destination."""
        self.out.write_text('existing')
        for path in (self.out, self.file):
            with pytest.raises(FileExistsError):
                self.db.migrate(path)
        assert self.out.read_text() == 'existing'


# !SECTION
