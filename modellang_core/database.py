"""
:mod:`modellang_core.database` module.

SQLite snapshots of linked MODEL programs and verified Horn derivations.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from collections.abc import Generator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self, TypedDict

from .kernel import require
from .logic.horn import Atom as Atom
from .logic.horn import Proof
from .logic.inference import _extend
from .modules import validate
from .provenance import sources as sources
from .syntax import Facts, dump_ir, parse

# !SECTION


# SECTION: PROTECTED CONSTANTS


_MAX_REVISION = 2**63 - 1
_OFFSET = re.compile(
    r'(?:Z|[+-](?:[01][0-9]|2[0-3])(?::?[0-5][0-9](?::?[0-5][0-9](?:[.,][0-9]+)?)?)?)\Z',
)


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
 modules TEXT NOT NULL, ir TEXT NOT NULL, bindings TEXT NOT NULL, UNIQUE(scope,version));
CREATE TABLE edges(
 revision INTEGER NOT NULL REFERENCES revisions(id), ordinal INTEGER NOT NULL,
 p TEXT NOT NULL, x TEXT NOT NULL, y TEXT NOT NULL, asserted INTEGER NOT NULL,
 reason TEXT NOT NULL, parents TEXT NOT NULL, PRIMARY KEY(revision,p,x,y)) WITHOUT ROWID;
CREATE INDEX reverse_edges ON edges(revision,p,y,x);
CREATE UNIQUE INDEX proof_order ON edges(revision,ordinal);
CREATE TABLE segments(
 revision INTEGER NOT NULL REFERENCES revisions(id),
 part INTEGER NOT NULL REFERENCES revisions(id), PRIMARY KEY(revision,part)) WITHOUT ROWID;
CREATE VIEW visible_edges AS SELECT s.revision,e.ordinal,e.p,e.x,e.y,e.asserted,e.reason,e.parents
 FROM segments s JOIN edges e ON e.revision=s.part;
CREATE INDEX by_time ON revisions(scope,created,id);
COMMIT;
"""
SUMMARY = 'id,scope,version,created,mode,asserted,derived,processed'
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


# SECTION: FUNCTIONS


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


def _inserted_id(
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


class Database:
    """A revisioned SQLite store for ontologies and derivation evidence."""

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

    def close(self: Self) -> None:
        """
        Release the SQLite connection.
        """
        self.conn.close()

    def __enter__(self: Self) -> Database:
        """
        Enter a database context.

        Returns
        -------
        "Database"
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

    @contextmanager
    def transaction(
        self: Self,
        *,
        dry_run: bool = False,
    ) -> Generator[Database]:
        """
        Group writes into one immediate transaction.

        Parameters
        ----------
        dry_run : bool, optional
            Roll back successful writes as well as failures.

        Yields
        ------
        Database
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
        row = self.conn.execute(
            f'SELECT {SUMMARY}{_PAYLOADS[payload]} FROM revisions '
            f'WHERE {where} ORDER BY version DESC LIMIT 1',
            args,
        ).fetchone()
        if row is None:
            target = scope if at is None else f'{scope} {at}'
            raise ValueError(f'unknown ontology or revision: {target}')
        return row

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

    def load(
        self: Self,
        source: str,
        path: Path | None = None,
        *,
        rebuild: bool = False,
    ) -> Revision:
        """
        Validate and store a revision atomically.

        Parameters
        ----------
        source : str
            Ontology contents.
        path : Path, optional
            Base location for imports.
        rebuild : bool, optional
            Recompute derived information from scratch.

        Returns
        -------
        Revision
            Summary of the stored revision.

        Raises
        ------
        ValueError
            If the proposed ontology fails validation.
        """
        if not self.conn.in_transaction:
            with self.transaction():
                return self.load(source, path, rebuild=rebuild)
        program = parse(source, path)
        name, facts, rules, _ = program
        scope = getattr(facts, 'schema', {}).get('namespace', name)
        ir = dump_ir(program)
        old = self.conn.execute(
            'SELECT id,version,ir FROM revisions WHERE scope=? ORDER BY version DESC LIMIT 1',
            (scope,),
        ).fetchone()
        trusted = False
        previous = None
        if old and not rebuild:
            prior = json.loads(old['ir'])
            if prior['rules'] == json.loads(ir)['rules'] and all(
                tuple(a) in facts for a in prior['facts']
            ):
                if self._cache is not None and self._cache[0] == self._stamp(old['id']):
                    previous = self._cache[1]
                    trusted = True
                else:
                    previous = self.proof(old['id'])
                # A moved premise or promoted conclusion changes its support.
                if any(
                    a in previous and previous[a] != (label, ())
                    for a, label in facts.items()
                ):
                    previous = None
                    trusted = False
        proof, processed = _extend(facts, rules, previous, trusted)
        validate(facts, proof)
        if 'formulas' in getattr(facts, 'schema', {}):
            from .logic.proofs.prover import Prover

            Prover(facts, rules).consistent()
        version = old['version'] + 1 if old else 1
        mode = 'incremental' if previous is not None else 'rebuild'
        created = datetime.now(UTC).isoformat(timespec='microseconds')
        bindings = {}
        if isinstance(facts, Facts) and hasattr(facts, 'module'):
            bindings = {
                'root': scope,
                'version': facts.module.version,
                'aliases': {a: m.namespace for a, m in facts.module.imports.items()},
                'relations': sorted(
                    p for p, sig in facts.signatures.items() if sig.kind == 'relation'
                ),
            }
        if isinstance(facts, Facts) and scope in getattr(facts, 'schema', {}).get(
            'discovery',
            {},
        ):
            from .discovery import discover

            bindings['discoveries'] = discover(facts, rules, proof, prove=True)
        if any(
            cfg['method'] == 'automatic'
            for cfg in getattr(facts, 'schema', {}).get('strategies', {}).values()
        ):
            from .logic.proofs.search import run_search

            bindings['searches'] = run_search(program)
        bindings['counts'] = dict(Counter(a[0] for a in proof))
        rid = _inserted_id(
            self.conn.execute(
                'INSERT INTO revisions VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?)',
                (
                    scope,
                    version,
                    created,
                    mode,
                    len(facts),
                    len(proof) - len(facts),
                    processed,
                    source,
                    json.dumps(sources(facts), ensure_ascii=False),
                    ir,
                    json.dumps(bindings),
                ),
            ),
        )
        skip = 0
        if self.schema == 2:
            if previous is not None:
                depth = self.conn.execute(
                    'SELECT count(*) FROM segments WHERE revision=?',
                    (old['id'],),
                ).fetchone()[0]
                if depth < 32:
                    self._share(rid, old['id'])
                    skip = len(previous)
            if len(proof) > skip:
                self.conn.execute('INSERT INTO segments VALUES(?,?)', (rid, rid))
        self.conn.executemany(
            'INSERT INTO edges VALUES(?,?,?,?,?,?,?,?)',
            (
                (rid, i, *a, int(a in facts), reason, json.dumps(parents))
                for i, (a, (reason, parents)) in enumerate(proof.items())
                if i >= skip
            ),
        )
        self._cache = (self._stamp(rid), proof)
        return self.revision(scope, version)

    def revert(
        self: Self,
        scope: str,
        at: int | str,
    ) -> Revision:
        """
        Restore an earlier revision as a new version.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str
            Revision number or timestamp to restore.

        Returns
        -------
        Revision
            New revision summary.

        Raises
        ------
        ValueError
            If no matching version exists.
        """
        with self.transaction():
            old = self.revision(scope, at)
            v = self.revision(scope)['version'] + 1
            rid = _inserted_id(
                self.conn.execute(
                    """INSERT INTO revisions
            SELECT NULL,scope,?,?,?,asserted,derived,0,source,modules,ir,bindings FROM revisions WHERE id=?""",
                    (
                        v,
                        datetime.now(UTC).isoformat(timespec='microseconds'),
                        f'revert:{old['version']}',
                        old['id'],
                    ),
                ),
            )
            if self.schema == 2:
                self._share(rid, old['id'])
            else:
                self.conn.execute(
                    'INSERT INTO edges SELECT ?,ordinal,p,x,y,asserted,reason,parents FROM edges WHERE revision=?',
                    (rid, old['id']),
                )
            return self.revision(scope, v)

    def export(
        self: Self,
        scope: str,
        at: int | str | None = None,
        fmt: str = 'model',
    ) -> str | dict[str, object]:
        """
        Export the stored source, IR, or structured evidence.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.
        fmt : str, optional
            Choose model, ir, or json.

        Returns
        -------
        str or dict[str,object]
            Text for model or ir, a mapping for json.

        Raises
        ------
        ValueError
            If the format or revision is unknown.
        """
        require(fmt in ('model', 'ir', 'json'), 'expected model, ir or json')
        row = self._revision_row(scope, at, fmt)
        if fmt != 'json':
            return row['source' if fmt == 'model' else 'ir']
        return dict(
            **{
                k: v
                for k, v in json.loads(row['bindings']).items()
                if k in ('discoveries', 'searches')
            },
            revision={key: row[key] for key in SUMMARY.split(',')},
            source=row['source'],
            modules=json.loads(row['modules']),
            ir=json.loads(row['ir']),
            edges=[
                dict(atom=a, reason=r, parents=p)
                for a, (r, p) in self.proof(row['id']).items()
            ],
        )

    def query(
        self: Self,
        text: str,
        *,
        plan: bool = False,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Query a revision using the MODEL database language.

        Parameters
        ----------
        text : str
            Selection or discovery request.
        plan : bool, optional
            Include query planning details.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Query results and requested metadata.

        Raises
        ------
        ValueError
            If parsing or binding fails.
        """
        from .query import execute

        return execute(self, text, plan=plan, at=at)

    def search(
        self: Self,
        scope: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Retrieve stored search results for a namespace.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Proof search records and revision metadata.

        Raises
        ------
        ValueError
            If the requested revision or data is unavailable.
        """
        metadata, bindings = self._report(scope, at, 'bindings')
        rows = bindings.get('searches')
        require(rows is not None, 'no automatic proof searches stored for ' + scope)
        return dict(**metadata, reports=rows)

    def analogy(
        self: Self,
        scope: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Read analogy evidence for a namespace.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Mapping results for the revision.

        Raises
        ------
        ValueError
            If the requested revision or data is unavailable.
        """
        metadata, schema = self._report(scope, at)
        data = schema.get('analogy')
        if not isinstance(data, dict) or not data:
            raise ValueError('no analogy report for ' + scope)
        return dict(**metadata, **data)

    def citations(
        self: Self,
        scope: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Read document citations for a namespace.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Citations with revision metadata.

        Raises
        ------
        ValueError
            If the requested revision or data is unavailable.
        """
        metadata, schema = self._report(scope, at)
        reports = schema.get('citations')
        data = reports.get(scope) if isinstance(reports, dict) else None
        if not isinstance(data, dict) or not data:
            raise ValueError('no document citations for ' + scope)
        return dict(**metadata, **data)

    def induction(
        self: Self,
        scope: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Read induction evidence for a namespace.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Induction data with revision metadata.

        Raises
        ------
        ValueError
            If the requested revision or data is unavailable.
        """
        metadata, schema = self._report(scope, at)
        reports = schema.get('induction')
        data = reports.get(scope) if isinstance(reports, dict) else None
        if not isinstance(data, dict) or not data:
            raise ValueError('no induction plan for ' + scope)
        return dict(**metadata, **data)

    def probability(
        self: Self,
        scope: str,
        expression: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Evaluate a probability expression at a revision.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        expression : str
            Numeric or probabilistic expression.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Evaluation and revision metadata.

        Raises
        ------
        ValueError
            If the model or expression is invalid.
        """
        from .math.probability import engine

        metadata, schema = self._report(scope, at)
        calculator = engine(schema, scope)
        return dict(**metadata, **calculator.result(expression))

    def modal(
        self: Self,
        scope: str,
        world: str,
        statement: str,
        at: int | str | None = None,
    ) -> dict[str, object]:
        """
        Evaluate a modal claim at a stored world.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        world : str
            Starting world.
        statement : str
            Modal claim.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        dict[str,object]
            Verdict with revision metadata.

        Raises
        ------
        ValueError
            If the world or statement is invalid.
        """
        from .logic.modal import query

        metadata, ir = self._report(scope, at)
        frames = ir.get('modal')
        frame = frames.get(scope) if isinstance(frames, dict) else None
        if not isinstance(frame, dict):
            raise ValueError('no modal frame in ' + scope)
        return dict(**metadata, **query(frame, world, statement))

    def why(
        self: Self,
        scope: str,
        statement: str,
        at: int | str | None = None,
    ) -> list[dict[str, object]]:
        """
        Trace the support for a ground statement.

        Parameters
        ----------
        scope : str
            Ontology namespace.
        statement : str
            Fact to explain.
        at : int or str, optional
            Revision number or timestamp with a UTC offset.

        Returns
        -------
        list[dict[str,object]]
            Supporting edges in proof order.

        Raises
        ------
        ValueError
            If the statement is not a valid ground request.
        """
        from .query import why

        return why(self, scope, statement, at)

    def migrate(
        self: Self,
        destination: str | Path,
        *,
        keep_order: bool = False,
    ) -> dict[str, object]:
        """
        Copy revisions into a new store using the current schema.

        Parameters
        ----------
        destination : str or Path
            Unused destination path.
        keep_order : bool, optional
            Preserve the original proof ordering.

        Returns
        -------
        dict[str,object]
            Migration statistics.

        Raises
        ------
        ValueError
            If migration cannot preserve the required invariants.
        """
        from .migration import migrate

        return migrate(self, destination, keep_order=keep_order)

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


# !SECTION
