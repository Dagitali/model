"""
:mod:`modellang_core.storage.revision` module.

Manage SQLite connections, revision selection, and stored proof rows.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self, TypedDict

from ..kernel import require
from ..logic.horn import Proof

# SECTION: PROTECTED CONSTANTS


_MAX_REVISION = 2**63 - 1
_OFFSET = re.compile(
    r'(?:Z|[+-](?:[01][0-9]|2[0-3])'
    r'(?::?[0-5][0-9](?::?[0-5][0-9](?:[.,][0-9]+)?)?)?)\Z',
)

# Query only the payloads needed by the caller, alongside the same revision.
_PAYLOADS = {
    'summary': '',
    'model': ',source',
    'ir': ',ir',
    'bindings': ',bindings',
    'query': ',bindings,ir',
    'json': ',source,modules,ir,bindings',
}

# !SECTION


# SECTION: CONSTANTS


APP_ID = 0x4D4F444C
SCHEMA = f"""
BEGIN IMMEDIATE;
PRAGMA application_id={APP_ID};
PRAGMA user_version=2;
CREATE TABLE revisions(
 id INTEGER PRIMARY KEY, scope TEXT NOT NULL, version INTEGER NOT NULL,
 created TEXT NOT NULL, mode TEXT NOT NULL, asserted INTEGER NOT NULL,
 derived INTEGER NOT NULL, processed INTEGER NOT NULL, source TEXT NOT NULL,
 modules TEXT NOT NULL, ir TEXT NOT NULL, bindings TEXT NOT NULL,
 UNIQUE(scope,version));
CREATE TABLE edges(
 revision INTEGER NOT NULL REFERENCES revisions(id), ordinal INTEGER NOT NULL,
 p TEXT NOT NULL, x TEXT NOT NULL, y TEXT NOT NULL, asserted INTEGER NOT NULL,
 reason TEXT NOT NULL, parents TEXT NOT NULL,
 PRIMARY KEY(revision,p,x,y)) WITHOUT ROWID;
CREATE INDEX reverse_edges ON edges(revision,p,y,x);
CREATE UNIQUE INDEX proof_order ON edges(revision,ordinal);
CREATE TABLE segments(
 revision INTEGER NOT NULL REFERENCES revisions(id),
 part INTEGER NOT NULL REFERENCES revisions(id),
 PRIMARY KEY(revision,part)) WITHOUT ROWID;
CREATE VIEW visible_edges AS
SELECT s.revision,e.ordinal,e.p,e.x,e.y,e.asserted,e.reason,e.parents
 FROM segments s JOIN edges e ON e.revision=s.part;
CREATE INDEX by_time ON revisions(scope,created,id);
COMMIT;
"""
SUMMARY = 'id,scope,version,created,mode,asserted,derived,processed'


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _revision_selector(
    at: int | str,
) -> int | str:
    """
    Validate a scope version or normalize a timestamp for SQLite.

    Parameters
    ----------
    at : int or str
        Decimal version or offset-aware ISO timestamp.

    Returns
    -------
    int or str
        Version number or UTC timestamp in the stored microsecond format.

    Raises
    ------
    ValueError
        If the version, timestamp, or normalized UTC instant is invalid.
    """
    if isinstance(at, str) and at.isdecimal():
        # Bound conversion even when a query contains thousands of digits.
        digits = at.lstrip('0') or '0'
        require(
            len(digits) <= len(str(_MAX_REVISION)),
            'revision exceeds SQLite integer range',
        )
        at = int(digits)
    if isinstance(at, int) and not isinstance(at, bool):
        require(at >= 0, 'expected a nonnegative revision number')
        require(at <= _MAX_REVISION, 'revision exceeds SQLite integer range')
        return at
    message = 'expected a revision number or ISO timestamp with a UTC offset'
    if not isinstance(at, str):
        raise ValueError(message)
    try:
        instant = datetime.fromisoformat(at)
    except ValueError as exc:
        raise ValueError(message) from exc
    require(instant.tzinfo is not None, 'time requires a UTC offset')
    # fromisoformat normalizes overflowing offset minutes and seconds.
    require(_OFFSET.search(at), 'invalid UTC offset')
    try:
        return instant.astimezone(UTC).isoformat(timespec='microseconds')
    except OverflowError as exc:
        raise ValueError('timestamp outside the supported UTC calendar') from exc


def _summary(
    row: sqlite3.Row,
) -> Revision:
    """
    Project the shared revision fields from a SQLite result.

    Parameters
    ----------
    row : sqlite3.Row
        Stored revision with the summary columns.

    Returns
    -------
    Revision
        Public summary without internal payloads.
    """
    return Revision(
        id=row['id'],
        scope=row['scope'],
        version=row['version'],
        created=row['created'],
        mode=row['mode'],
        asserted=row['asserted'],
        derived=row['derived'],
        processed=row['processed'],
    )


# !SECTION


# SECTION: FUNCTIONS


def inserted_id(
    cursor: sqlite3.Cursor,
) -> int:
    """
    Read the identifier assigned to a newly inserted revision.

    Parameters
    ----------
    cursor : sqlite3.Cursor
        Result of inserting a revision.

    Returns
    -------
    int
        Revision identifier used by edges and segments.

    Raises
    ------
    ValueError
        If SQLite returned no identifier.
    """
    if cursor.lastrowid is None:
        raise ValueError('missing revision identifier')
    return cursor.lastrowid


# !SECTION


# SECTION: CLASSES


class Revision(TypedDict):
    """Describe the persisted summary shared by load, history, and revert."""

    id: int
    scope: str
    version: int
    created: str
    mode: str
    asserted: int
    derived: int
    processed: int


class RevisionStore:
    """Manage SQLite transactions and access to stored revisions."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        file: str | Path,
        *,
        create: bool = False,
    ) -> None:
        """
        Open an ontology database or create a new store.

        Parameters
        ----------
        file : str or Path
            Database path or :memory: for a temporary store.
        create : bool, optional
            Require a new file rather than opening an existing store.

        Raises
        ------
        ValueError
            If the store has an unsupported schema.
        """
        path = Path(file).resolve()
        if str(file) == ':memory:':
            self.conn = sqlite3.connect(':memory:', isolation_level=None)
            create = True
        else:
            if create:
                with path.open('xb'):
                    pass
            self.conn = sqlite3.connect(
                path.as_uri() + '?mode=rw',
                uri=True,
                isolation_level=None,
                timeout=10,
            )
        self.conn.row_factory = sqlite3.Row
        try:
            self.conn.execute('PRAGMA foreign_keys=ON')
            self.conn.execute('PRAGMA trusted_schema=OFF')
            if create:
                self.conn.executescript(SCHEMA)
            self._cache: tuple[tuple[int, int, int], Proof] | None = None
            self.schema = self.conn.execute('PRAGMA user_version').fetchone()[0]
            require(
                self.conn.execute('PRAGMA application_id').fetchone()[0] == APP_ID
                and self.schema in (1, 2),
                'not a supported MODEL database',
            )
            if self.schema == 1:
                self.conn.execute(
                    'CREATE TEMP VIEW visible_edges AS SELECT * FROM main.edges',
                )
        except Exception:
            self.close()
            raise

    # !SECTION

    # SECTION: Magic Methods (Context Manager)

    def __enter__(self: Self) -> Self:
        """
        Enter a database context.

        Returns
        -------
        Self
            This open database.
        """
        return self

    def __exit__(
        self: Self,
        *exc: object,
    ) -> None:
        """
        Close the connection on leaving the context.

        Parameters
        ----------
        exc : tuple
            Exception information supplied by the context manager.
        """
        self.close()

    # !SECTION

    # SECTION: Instance Methods

    def backup(
        self: Self,
        dest: str | Path,
    ) -> None:
        """
        Write and integrity-check a new SQLite backup.

        Parameters
        ----------
        dest : str or Path
            Unused backup path.

        Raises
        ------
        ValueError
            If a transaction is active or verification fails.
        """
        require(not self.conn.in_transaction, 'finish transaction before backup')
        path = Path(dest)
        with path.open('xb'):
            pass
        try:
            with closing(sqlite3.connect(path)) as target:
                self.conn.backup(target)
                require(
                    target.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                    and not target.execute('PRAGMA foreign_key_check').fetchall(),
                    'database integrity check failed',
                )
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def close(self: Self) -> None:
        """
        Release the SQLite connection.
        """
        self.conn.close()

    def history(
        self: Self,
        scope: str | None = None,
    ) -> list[Revision]:
        """
        List revision summaries in insertion order.

        Parameters
        ----------
        scope : str, optional
            Limit the history to one namespace.

        Returns
        -------
        list[Revision]
            Matching revisions.
        """
        sql = f'SELECT {SUMMARY} FROM revisions'
        rows = self.conn.execute(
            sql + (' WHERE scope=?' if scope else '') + ' ORDER BY id',
            (scope,) if scope else (),
        )
        return [_summary(row) for row in rows]

    def proof(
        self: Self,
        rid: int,
    ) -> Proof:
        """
        Recover ordered proof steps for a database revision.

        Parameters
        ----------
        rid : int
            Internal database revision ID.

        Returns
        -------
        Proof
            Reasons and parents keyed by visible atoms.
        """
        result = {}
        for r in self.conn.execute(
            'SELECT * FROM visible_edges WHERE revision=? ORDER BY ordinal',
            (rid,),
        ):
            result[r['p'], r['x'], r['y']] = (
                r['reason'],
                tuple(map(tuple, json.loads(r['parents']))),
            )
        return result

    def revision(
        self: Self,
        scope: str,
        at: int | str | None = None,
    ) -> Revision:
        """
        Look up a revision for a namespace.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        Revision
            Latest matching revision summary.

        Raises
        ------
        ValueError
            If the requested revision or data is unavailable.
        """
        return _summary(self._revision_row(scope, at, 'summary'))

    def storage(
        self: Self,
        scope: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Measure storage sharing for a namespace.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Written, shared, and logical edge counts.

        Raises
        ------
        ValueError
            If the requested revision or data is unavailable.
        """
        rev = self.revision(scope, at)
        rid = rev['id']
        stored = self.conn.execute(
            'SELECT count(*) FROM edges WHERE revision=?',
            (rid,),
        ).fetchone()[0]
        parts = (
            self.conn.execute(
                'SELECT count(*) FROM segments WHERE revision=?',
                (rid,),
            ).fetchone()[0]
            if self.schema == 2
            else 1
        )
        total = rev['asserted'] + rev['derived']
        return dict(
            scope=scope,
            version=rev['version'],
            schema=self.schema,
            segments=parts,
            logical_edges=total,
            written_edges=stored,
            shared_edges=total - stored,
        )

    @contextmanager
    def transaction(
        self: Self,
        *,
        dry_run: bool = False,
    ) -> Generator[Self]:
        """
        Group writes into one immediate transaction.

        Parameters
        ----------
        dry_run : bool, optional
            Roll back successful writes as well as failures.

        Yields
        ------
        Self
            This database with an open transaction.

        Raises
        ------
        ValueError
            If another transaction is already open.
        """
        require(not self.conn.in_transaction, 'nested transactions are unsupported')
        self.conn.execute('BEGIN IMMEDIATE')
        try:
            yield self
            if dry_run:
                self._cache = None
                self.conn.rollback()
            else:
                self.conn.commit()
        except BaseException:
            self._cache = None
            self.conn.rollback()
            raise

    # !SECTION

    # SECTION: Protected Instance Methods

    def _report(
        self: Self,
        scope: str,
        at: int | str | None,
        field: Literal['ir', 'bindings'] = 'ir',
    ) -> tuple[dict[str, object], dict[str, object]]:
        """
        Read a stored report and its public revision metadata.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp.
        field : str, optional
            JSON payload containing the requested report.

        Returns
        -------
        tuple
            Report metadata and the decoded payload.

        Raises
        ------
        ValueError
            If the requested revision or stored report is invalid.
        """
        row = self._revision_row(scope, at, field)
        metadata = dict(scope=scope, version=row['version'], recorded=row['created'])
        payload = json.loads(row[field])
        if not isinstance(payload, dict):
            raise ValueError(f'invalid revision {field}')
        return metadata, payload

    def _revision_row(
        self: Self,
        scope: str,
        at: int | str | None,
        payload: str,
    ) -> sqlite3.Row:
        """
        Select revision metadata and requested data in one SQLite read.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Version or timestamp, defaulting to the latest revision.
        payload : str
            Key into the fixed set of column projections.

        Returns
        -------
        sqlite3.Row
            Revision summary with the selected stored fields.

        Raises
        ------
        ValueError
            If no revision matches the request.
        """
        where = 'scope=?'
        args: list[str | int] = [scope]
        if at is not None:
            selector = _revision_selector(at)
            where += (
                ' AND version=?' if isinstance(selector, int) else ' AND created<=?'
            )
            args.append(selector)
        row: sqlite3.Row | None = self.conn.execute(
            f'SELECT {SUMMARY}{_PAYLOADS[payload]} FROM revisions '
            f'WHERE {where} ORDER BY version DESC LIMIT 1',
            args,
        ).fetchone()
        if row is None:
            target = scope if at is None else f'{scope} {at}'
            raise ValueError(f'unknown ontology or revision: {target}')
        return row

    def _share(
        self: Self,
        rid: int,
        base: int,
    ) -> None:
        """
        Share unchanged revision data with its base.

        Parameters
        ----------
        rid : int
            Revision identifier in the open database.
        base : int
            Revision whose segments are reused.
        """
        self.conn.execute(
            'INSERT INTO segments SELECT ?,part FROM segments WHERE revision=?',
            (rid, base),
        )

    def _stamp(
        self: Self,
        rid: int,
    ) -> tuple[int, int, int]:
        """
        Identify a revision and its connection state for cache invalidation.

        Parameters
        ----------
        rid : int
            Revision identifier in the open database.

        Returns
        -------
        tuple
            Revision and connection counters used by the cache.
        """
        return (
            rid,
            self.conn.total_changes,
            self.conn.execute('PRAGMA data_version').fetchone()[0],
        )

    # !SECTION


# !SECTION
