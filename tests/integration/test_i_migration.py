"""
:mod:`tests.integration.test_i_migration` module.

Test database migration and failure recovery.

Notes
-----
Verify history and proofs and protect existing destination files.
"""

import json
from pathlib import Path
from typing import Self
from unittest.mock import Mock

import pytest

from modellang_core import Database
from modellang_core.benchmark import chain
from modellang_core.logic import Atom
from tests.support.cli import invoke

# SECTION: CONSTANTS


OLD = Path('examples/database/routes.modeldb')
Q = 'SELECT ?end FROM Routes WHERE A direct+ ?end'


# !SECTION


# SECTION: TESTS


class TestMigration:
    """Exercise database migration and failure recovery."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        request: pytest.FixtureRequest,
        tmp_path: Path,
    ) -> None:
        """
        Prepare isolated files for migration checks.

        Parameters
        ----------
        request : pytest.FixtureRequest
            Register database cleanup before loading examples.
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.root = tmp_path
        self.out = self.root / 'upgrade test.modeldb'
        self.file = self.root / 'old.modeldb'
        self.file.write_bytes(OLD.read_bytes())
        self.db = Database(self.file)
        request.addfinalizer(self.db.close)

    def test_history_and_proofs(self: Self) -> None:
        """Preserve revision history and proof evidence."""
        report = self.db.migrate(self.out)
        assert (report['source_rows'], report['destination_rows']) == (22, 13)
        assert self.file.read_bytes() == OLD.read_bytes()
        with Database(self.out) as upgraded:
            assert self.db.history() == upgraded.history()
            for r in self.db.history():
                v = r['version']
                assert isinstance(v, int)
                assert self.db.query(Q, at=v) == upgraded.query(Q, at=r['created'])
                assert self.db.proof(r['id']) == upgraded.proof(r['id'])
                for fmt in ('model', 'ir'):
                    assert self.db.export('Routes', v, fmt) == upgraded.export(
                        'Routes',
                        v,
                        fmt,
                    )

                def steps(
                    db: Database,
                    v: int = v,
                ) -> dict[Atom, tuple[str, list[Atom]]]:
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
                    result = {}
                    for step in db.why('Routes', 'A reachable C', v):
                        atom = step['atom']
                        reason = step['reason']
                        parents = step['parents']
                        assert isinstance(atom, tuple) and len(atom) == 3
                        assert isinstance(reason, str)
                        assert isinstance(parents, list)
                        result[atom] = (reason, parents)
                    return result

                assert steps(self.db) == steps(upgraded)
            upgraded.revert('Routes', 1)
            assert upgraded.query(Q)['rows'] == self.db.query(Q, at=1)['rows']

    def test_exact_cli(self: Self) -> None:
        """Check migration output through the CLI."""
        code, out, *_ = invoke(
            'db',
            'migrate',
            str(self.file),
            str(self.out),
            '--keep-order',
        )
        assert code == 0
        assert json.loads(out)['reordered_revisions'] == 0
        with Database(self.out) as db:
            for v in (1, 2):
                assert db.export('Routes', v, 'json') == self.db.export(
                    'Routes',
                    v,
                    'json',
                )

    def test_multiple_scopes(self: Self) -> None:
        """Preserve multiple reasoning scopes."""
        p = Path('examples/interop/geometry.model')
        self.db.load(p.read_text(), p)
        self.db.revert('Routes', 1)
        self.db.load(chain(5))
        self.db.load(chain(6))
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

    def test_refuse_overwrite(self: Self) -> None:
        """Refuse to overwrite an existing destination."""
        self.out.write_text('existing')
        for path in (self.out, self.file):
            with pytest.raises(FileExistsError):
                self.db.migrate(path)
        assert self.out.read_text() == 'existing'

    def test_publish_failure(
        self: Self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Isolate failures during final publication.

        Parameters
        ----------
        monkeypatch : pytest.MonkeyPatch
            Restore the file operation after simulating a failure.
        """
        link = Mock(side_effect=OSError('failed'))
        monkeypatch.setattr('modellang_core.migration.os.link', link)
        with pytest.raises(OSError, match='failed'):
            self.db.migrate(self.out)
        link.assert_called_once()
        assert list(self.root.iterdir()) == [self.file]
        assert not self.db.conn.in_transaction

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
        with pytest.raises(ValueError):
            self.db.migrate(self.out)
        assert not self.out.exists()

    def test_active_transaction(self: Self) -> None:
        """Guard against active transactions."""
        with self.db.transaction():
            with pytest.raises(ValueError):
                self.db.migrate(self.out)
            assert self.db.conn.in_transaction

    def test_empty(self: Self) -> None:
        """Handle an empty store."""
        with Database(':memory:') as empty:
            assert empty.migrate(self.out)['revisions'] == 0
        with Database(self.out) as db:
            assert db.history() == []


# !SECTION
