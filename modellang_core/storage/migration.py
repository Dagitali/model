"""
:mod:`modellang_core.storage.migration` module.

Repack a consistent read snapshot into a checked, new schema-2 file.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path
from sqlite3 import Row
from tempfile import TemporaryDirectory
from typing import Any

from ..kernel import require
from ..logic.horn import Atom, Proof, Rule, verify
from ..logic.inference import extend
from .revision import RevisionStore

# SECTION: FUNCTIONS


def integrity(
    db: RevisionStore,
) -> None:
    """
    Check SQLite integrity before accepting the database.

    Parameters
    ----------
    db : RevisionStore
        Open database containing the requested revision.
    """
    require(
        db.conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        and not db.conn.execute('PRAGMA foreign_key_check').fetchone(),
        'database integrity check failed',
    )


def checked_proof(
    db: RevisionStore,
    row: Row,
) -> Proof:
    """
    Replay stored steps and recompute their consequences independently.

    Parameters
    ----------
    db : RevisionStore
        Open database containing the requested revision.
    row : sqlite3.Row
        Stored revision to verify or copy.

    Returns
    -------
    dict
        Recomputed proof indexed by ground fact.
    """
    ir = json.loads(row['ir'])
    declared = {tuple(a) for a in ir['facts']}
    facts: dict[Atom, str] = {}
    rules = [
        Rule(r['name'], tuple(map(tuple, r['body'])), tuple(r['head']))
        for r in ir['rules']
    ]
    proof = db.proof(row['id'])
    rows = db.conn.execute(
        'SELECT ordinal,p,x,y,asserted FROM visible_edges'
        ' WHERE revision=? ORDER BY ordinal',
        (row['id'],),
    )
    count = 0
    for i, (ordinal, p, x, y, asserted) in enumerate(rows):
        a = (p, x, y)
        label, parents = proof[a]
        require(
            ordinal == i
            and asserted == int(a in declared)
            and bool(parents) == (a not in declared),
            'invalid proof row',
        )
        if asserted:
            facts[a] = label
        count += 1
    require(
        count == len(proof) == row['asserted'] + row['derived']
        and facts.keys() == declared
        and len(facts) == row['asserted'],
        'invalid revision counts',
    )
    require(
        Counter(a[0] for a in proof) == json.loads(row['bindings'])['counts'],
        'invalid predicate counts',
    )
    verify(proof, facts, rules)
    require(extend(facts, rules)[0].keys() == proof.keys(), 'incomplete closure')
    return proof


def copy_revision(
    target: RevisionStore,
    row: Row,
    proof: Proof,
    base: int | None,
    keep_order: bool,
) -> int:
    """
    Copy a revision and report whether its proof changed.

    Parameters
    ----------
    target : RevisionStore
        Open destination database.
    row : sqlite3.Row
        Stored revision to verify or copy.
    proof : dict
        Derived atoms and their supporting evidence.
    base : object
        Starting context for the operation.
    keep_order : bool
        Whether to retain the original proof step order.

    Returns
    -------
    int
        One for a changed proof and zero otherwise.
    """
    rid = row['id']
    target.conn.execute(
        'INSERT INTO revisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
        tuple(row),
    )
    prior = {}
    if base is not None:
        depth = target.conn.execute(
            'SELECT count(*) FROM segments WHERE revision=?',
            (base,),
        ).fetchone()[0]
        if depth < 32:
            candidate = target.proof(base)
            if all(proof.get(a) == s for a, s in candidate.items()) and (
                not keep_order or list(proof)[: len(candidate)] == list(candidate)
            ):
                prior = candidate
                target._share(rid, base)
    if len(prior) < len(proof):
        target.conn.execute('INSERT INTO segments VALUES(?,?)', (rid, rid))
        remaining = ((a, s) for a, s in proof.items() if a not in prior)
        target.conn.executemany(
            'INSERT INTO edges VALUES(?,?,?,?,?,?,?,?)',
            (
                (rid, i, *a, int(not parents), reason, json.dumps(parents))
                for i, (a, (reason, parents)) in enumerate(remaining, len(prior))
            ),
        )
    saved = target.conn.execute('SELECT * FROM revisions WHERE id=?', (rid,)).fetchone()
    actual = checked_proof(target, saved)
    require(tuple(saved) == tuple(row) and actual == proof, 'migration mismatch')
    changed = list(actual) != list(proof)
    require(not keep_order or not changed, 'proof order changed')
    return int(changed)


def migrate(
    source: RevisionStore,
    destination: Path | str,
    *,
    keep_order: bool = False,
) -> dict[str, Any]:
    """
    Rebuild a checked snapshot and report the migration counts.

    Parameters
    ----------
    source : RevisionStore
        Database snapshot to migrate.
    destination : Path or str
        New database file to create.
    keep_order : bool, optional
        Whether to retain the original proof step order.

    Returns
    -------
    dict
        Destination and counts of copied and updated records.

    Raises
    ------
    FileExistsError
        If the destination already exists.
    ValueError
        If a transaction is active or snapshot validation fails.
    """
    require(not source.conn.in_transaction, 'finish transaction before migration')
    dest = Path(destination).absolute()
    if os.path.lexists(dest):
        raise FileExistsError(f'destination already exists: {dest}')
    previous: dict[str, int] = {}
    versions: dict[tuple[str, int], int] = {}
    changed = logical = 0
    with TemporaryDirectory(dir=dest.parent) as folder:
        file = Path(folder) / 'upgrade.modeldb'
        source.conn.execute('BEGIN')
        try:
            integrity(source)
            before = source.conn.execute('SELECT count(*) FROM edges').fetchone()[0]
            with RevisionStore(file, create=True) as target:
                with target.transaction():
                    for row in source.conn.execute(
                        'SELECT * FROM revisions ORDER BY id',
                    ):
                        scope = row['scope']
                        base = previous.get(scope)
                        if row['mode'].startswith('revert:'):
                            base = versions.get((scope, int(row['mode'].split(':')[1])))
                        try:
                            proof = checked_proof(source, row)
                            changed += copy_revision(
                                target,
                                row,
                                proof,
                                base,
                                keep_order,
                            )
                        except (
                            ValueError,
                            TypeError,
                            KeyError,
                            IndexError,
                            AttributeError,
                        ) as exc:
                            raise ValueError(
                                f'{scope} version {row['version']}: {exc}',
                            ) from exc
                        logical += len(proof)
                        previous[scope] = versions[scope, row['version']] = row['id']
                integrity(target)
                after = target.conn.execute('SELECT count(*) FROM edges').fetchone()[0]
        finally:
            source.conn.rollback()
        # Publish only the closed, verified file. A competing creator wins safely.
        os.link(file, dest)
    return dict(
        destination=str(destination),
        source_schema=source.schema,
        target_schema=2,
        scopes=len(previous),
        revisions=len(versions),
        logical_edges=logical,
        source_rows=before,
        destination_rows=after,
        reordered_revisions=changed,
    )


# !SECTION
