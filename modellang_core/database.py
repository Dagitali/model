"""SQLite snapshots of linked MODEL programs and verified Horn derivations."""

import json
import sqlite3
from collections import Counter
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path

from .inference import _extend
from .modules import validate
from .syntax import parse, dump_ir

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
SUMMARY = "id,scope,version,created,mode,asserted,derived,processed"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sources(facts):
    result = {}

    def visit(module):
        if module.namespace in result:
            return
        result[module.namespace] = dict(
            source=module.source,
            imports={a: m.namespace for a, m in module.imports.items()},
        )
        for m in module.imports.values():
            visit(m)

    if hasattr(facts, "module"):
        visit(facts.module)
    return result


class Database:
    def __init__(self, file, *, create=False):
        path = Path(file).resolve()
        if str(file) == ":memory:":
            self.conn = sqlite3.connect(":memory:", isolation_level=None)
            create = True
        else:
            if create:
                with path.open("xb"):
                    pass
            self.conn = sqlite3.connect(
                path.as_uri() + "?mode=rw", uri=True, isolation_level=None, timeout=10
            )
        self.conn.row_factory = sqlite3.Row
        try:
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA trusted_schema=OFF")
            if create:
                self.conn.executescript(SCHEMA)
            self._cache = None
            self.schema = self.conn.execute("PRAGMA user_version").fetchone()[0]
            require(
                self.conn.execute("PRAGMA application_id").fetchone()[0] == APP_ID
                and self.schema in (1, 2),
                "not a supported MODEL database",
            )
            if self.schema == 1:
                self.conn.execute(
                    "CREATE TEMP VIEW visible_edges AS SELECT * FROM main.edges"
                )
        except Exception:
            self.close()
            raise

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    @contextmanager
    def transaction(self, *, dry_run=False):
        require(not self.conn.in_transaction, "nested transactions are unsupported")
        self.conn.execute("BEGIN IMMEDIATE")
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

    def revision(self, scope, at=None):
        where = "scope=?"
        args = [scope]
        if at is not None:
            if str(at).isdigit():
                where += " AND version=?"
                args.append(int(at))
            else:
                instant = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
                require(instant.tzinfo is not None, "time requires a UTC offset")
                where += " AND created<=?"
                args.append(
                    instant.astimezone(timezone.utc).isoformat(timespec="microseconds")
                )
        row = self.conn.execute(
            f"SELECT {SUMMARY} FROM revisions WHERE {where} ORDER BY version DESC LIMIT 1",
            args,
        ).fetchone()
        require(row is not None, f"unknown ontology or revision: {scope} {at or ''}")
        return dict(row)

    def history(self, scope=None):
        sql = f"SELECT {SUMMARY} FROM revisions"
        rows = self.conn.execute(
            sql + (" WHERE scope=?" if scope else "") + " ORDER BY id",
            (scope,) if scope else (),
        )
        return [dict(r) for r in rows]

    def _stamp(self, rid):
        return (
            rid,
            self.conn.total_changes,
            self.conn.execute("PRAGMA data_version").fetchone()[0],
        )

    def _share(self, rid, base):
        self.conn.execute(
            "INSERT INTO segments SELECT ?,part FROM segments WHERE revision=?",
            (rid, base),
        )

    def storage(self, scope, at=None):
        rev = self.revision(scope, at)
        rid = rev["id"]
        stored = self.conn.execute(
            "SELECT count(*) FROM edges WHERE revision=?", (rid,)
        ).fetchone()[0]
        parts = (
            self.conn.execute(
                "SELECT count(*) FROM segments WHERE revision=?", (rid,)
            ).fetchone()[0]
            if self.schema == 2
            else 1
        )
        total = rev["asserted"] + rev["derived"]
        return dict(
            scope=scope,
            version=rev["version"],
            schema=self.schema,
            segments=parts,
            logical_edges=total,
            written_edges=stored,
            shared_edges=total - stored,
        )

    def proof(self, rid):
        result = {}
        for r in self.conn.execute(
            "SELECT * FROM visible_edges WHERE revision=? ORDER BY ordinal", (rid,)
        ):
            result[r["p"], r["x"], r["y"]] = (
                r["reason"],
                tuple(map(tuple, json.loads(r["parents"]))),
            )
        return result

    def load(self, source, path=None, *, rebuild=False):
        if not self.conn.in_transaction:
            with self.transaction():
                return self.load(source, path, rebuild=rebuild)
        program = parse(source, path)
        name, facts, rules, _ = program
        scope = getattr(facts, "schema", {}).get("namespace", name)
        ir = dump_ir(program)
        old = self.conn.execute(
            "SELECT id,version,ir FROM revisions WHERE scope=? ORDER BY version DESC LIMIT 1",
            (scope,),
        ).fetchone()
        trusted = False
        previous = None
        if old and not rebuild:
            prior = json.loads(old["ir"])
            if prior["rules"] == json.loads(ir)["rules"] and all(
                tuple(a) in facts for a in prior["facts"]
            ):
                trusted = bool(self._cache and self._cache[0] == self._stamp(old["id"]))
                previous = self._cache[1] if trusted else self.proof(old["id"])
                # A moved premise or promoted conclusion changes its support.
                if any(
                    a in previous and previous[a] != (label, ())
                    for a, label in facts.items()
                ):
                    previous = None
                    trusted = False
        proof, processed = _extend(facts, rules, previous, trusted)
        validate(facts, proof)
        if "formulas" in getattr(facts, "schema", {}):
            from .prover import Prover

            Prover(facts, rules).consistent()
        version = old["version"] + 1 if old else 1
        mode = "incremental" if previous is not None else "rebuild"
        created = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        bindings = {}
        if hasattr(facts, "module"):
            bindings = {
                "root": scope,
                "version": facts.module.version,
                "aliases": {a: m.namespace for a, m in facts.module.imports.items()},
                "relations": sorted(
                    p for p, sig in facts.signatures.items() if sig.kind == "relation"
                ),
            }
        if scope in getattr(facts, "schema", {}).get("discovery", {}):
            from .discovery import discover

            bindings["discoveries"] = discover(facts, rules, proof, prove=True)
        if any(
            cfg["method"] == "automatic"
            for cfg in getattr(facts, "schema", {}).get("strategies", {}).values()
        ):
            from .search import run_search

            bindings["searches"] = run_search(program)
        bindings["counts"] = dict(Counter(a[0] for a in proof))
        rid = self.conn.execute(
            "INSERT INTO revisions VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?)",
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
        ).lastrowid
        skip = 0
        if self.schema == 2:
            if previous is not None:
                depth = self.conn.execute(
                    "SELECT count(*) FROM segments WHERE revision=?", (old["id"],)
                ).fetchone()[0]
                if depth < 32:
                    self._share(rid, old["id"])
                    skip = len(previous)
            if len(proof) > skip:
                self.conn.execute("INSERT INTO segments VALUES(?,?)", (rid, rid))
        self.conn.executemany(
            "INSERT INTO edges VALUES(?,?,?,?,?,?,?,?)",
            (
                (rid, i, *a, int(a in facts), reason, json.dumps(parents))
                for i, (a, (reason, parents)) in enumerate(proof.items())
                if i >= skip
            ),
        )
        self._cache = (self._stamp(rid), proof)
        return self.revision(scope, version)

    def revert(self, scope, at):
        with self.transaction():
            old = self.revision(scope, at)
            v = self.revision(scope)["version"] + 1
            rid = self.conn.execute(
                """INSERT INTO revisions
            SELECT NULL,scope,?,?,?,asserted,derived,0,source,modules,ir,bindings FROM revisions WHERE id=?""",
                (
                    v,
                    datetime.now(timezone.utc).isoformat(timespec="microseconds"),
                    f"revert:{old['version']}",
                    old["id"],
                ),
            ).lastrowid
            if self.schema == 2:
                self._share(rid, old["id"])
            else:
                self.conn.execute(
                    "INSERT INTO edges SELECT ?,ordinal,p,x,y,asserted,reason,parents FROM edges WHERE revision=?",
                    (rid, old["id"]),
                )
            return self.revision(scope, v)

    def export(self, scope, at=None, fmt="model"):
        rev = self.revision(scope, at)
        row = self.conn.execute(
            "SELECT source,modules,ir,bindings FROM revisions WHERE id=?", (rev["id"],)
        ).fetchone()
        if fmt == "model":
            return row["source"]
        if fmt == "ir":
            return row["ir"]
        require(fmt == "json", "expected model, ir or json")
        return dict(
            **{
                k: v
                for k, v in json.loads(row["bindings"]).items()
                if k in ("discoveries", "searches")
            },
            revision=rev,
            source=row["source"],
            modules=json.loads(row["modules"]),
            ir=json.loads(row["ir"]),
            edges=[
                dict(atom=a, reason=r, parents=p)
                for a, (r, p) in self.proof(rev["id"]).items()
            ],
        )

    def query(self, text, *, plan=False, at=None):
        from .query import execute

        return execute(self, text, plan=plan, at=at)

    def search(self, scope, at=None):
        rev = self.revision(scope, at)
        raw = self.conn.execute(
            "SELECT bindings FROM revisions WHERE id=?", (rev["id"],)
        ).fetchone()[0]
        rows = json.loads(raw).get("searches")
        require(rows is not None, "no automatic proof searches stored for " + scope)
        return dict(
            scope=scope, version=rev["version"], recorded=rev["created"], reports=rows
        )

    def analogy(self, scope, at=None):
        rev = self.revision(scope, at)
        data = json.loads(self.export(scope, rev["version"], "ir")).get("analogy")
        require(data, "no analogy report for " + scope)
        return dict(
            scope=scope, version=rev["version"], recorded=rev["created"], **data
        )

    def citations(self, scope, at=None):
        rev = self.revision(scope, at)
        schema = json.loads(self.export(scope, rev["version"], "ir"))
        data = schema.get("citations", {}).get(scope)
        require(data, "no document citations for " + scope)
        return dict(
            scope=scope, version=rev["version"], recorded=rev["created"], **data
        )

    def induction(self, scope, at=None):
        rev = self.revision(scope, at)
        schema = json.loads(self.export(scope, rev["version"], "ir"))
        data = schema.get("induction", {}).get(scope)
        require(data, "no induction plan for " + scope)
        return dict(
            scope=scope, version=rev["version"], recorded=rev["created"], **data
        )

    def probability(self, scope, expression, at=None):
        from .probability import engine

        rev = self.revision(scope, at)
        calculator = engine(json.loads(self.export(scope, rev["version"], "ir")), scope)
        return dict(
            scope=scope,
            version=rev["version"],
            recorded=rev["created"],
            **calculator.result(expression),
        )

    def modal(self, scope, world, statement, at=None):
        from .modal import query

        rev = self.revision(scope, at)
        ir = json.loads(self.export(scope, rev["version"], "ir"))
        frame = ir.get("modal", {}).get(scope)
        require(frame is not None, "no modal frame in " + scope)
        return dict(
            scope=scope,
            version=rev["version"],
            recorded=rev["created"],
            **query(frame, world, statement),
        )

    def why(self, scope, statement, at=None):
        from .query import why

        return why(self, scope, statement, at)

    def migrate(self, destination, *, keep_order=False):
        from .migration import migrate

        return migrate(self, destination, keep_order=keep_order)

    def backup(self, dest):
        require(not self.conn.in_transaction, "finish transaction before backup")
        path = Path(dest)
        with path.open("xb"):
            pass
        try:
            with closing(sqlite3.connect(path)) as target:
                self.conn.backup(target)
                require(
                    target.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                    and not target.execute("PRAGMA foreign_key_check").fetchall(),
                    "database integrity check failed",
                )
        except BaseException:
            path.unlink(missing_ok=True)
            raise
