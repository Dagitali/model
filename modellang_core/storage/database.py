"""
:mod:`modellang_core.storage.database` module.

SQLite snapshots of linked MODEL programs and verified Horn derivations.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

from ..kernel import require
from ..language.constraints import validate
from ..language.provenance import sources as sources
from ..language.syntax import Facts, dump_ir, parse
from ..logic.horn import Atom as Atom
from ..logic.inference import _extend
from .revision import SUMMARY, Revision, RevisionStore, inserted_id

# SECTION: CLASSES


class Database(RevisionStore):
    """A revisioned SQLite store for ontologies and derivation evidence."""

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
            text: str = row['source' if fmt == 'model' else 'ir']
            return text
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
            'SELECT id,version,ir FROM revisions'
            ' WHERE scope=? ORDER BY version DESC LIMIT 1',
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
            from ..logic.proofs.prover import Prover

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
            from ..discovery.analysis import discover

            bindings['discoveries'] = discover(facts, rules, proof, prove=True)
        if any(
            cfg['method'] == 'automatic'
            for cfg in getattr(facts, 'schema', {}).get('strategies', {}).values()
        ):
            from ..logic.proofs.search import run_search

            bindings['searches'] = run_search(program)
        bindings['counts'] = dict(Counter(a[0] for a in proof))
        rid = inserted_id(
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
        from ..logic.modal import query

        metadata, ir = self._report(scope, at)
        frames = ir.get('modal')
        frame = frames.get(scope) if isinstance(frames, dict) else None
        if not isinstance(frame, dict):
            raise ValueError('no modal frame in ' + scope)
        return dict(**metadata, **query(frame, world, statement))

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
        from ..math.probability import engine

        metadata, schema = self._report(scope, at)
        calculator = engine(schema, scope)
        return dict(**metadata, **calculator.result(expression))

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
            rid = inserted_id(
                self.conn.execute(
                    """INSERT INTO revisions
            SELECT NULL,scope,?,?,?,asserted,derived,0,source,modules,ir,bindings
            FROM revisions WHERE id=?""",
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
                    'INSERT INTO edges SELECT ?,ordinal,p,x,y,asserted,reason,parents'
                    ' FROM edges WHERE revision=?',
                    (rid, old['id']),
                )
            return self.revision(scope, v)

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


# !SECTION
