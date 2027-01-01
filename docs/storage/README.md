<!--
README.md
model/docs/storage

Copyright © 2026 Dagitali LLC.  All rights reserved.

Knowledge database operations and query examples.

Maintainer Notes
- Keep database commands aligned with the CLI.
-->

# MODEL Knowledge Databases

A .model file describes an ontology.  A .modeldb file stores immutable revisions of one or more
ontologies in SQLite.  Use the MODEL commands to write the database.  Direct SQL writes bypass
validation and proof checking.

- [Follow a Deduction Across Revisions](#follow-a-deduction-across-revisions)
- [Build and Recover a Database](#build-and-recover-a-database)
- [Select a Revision](#select-a-revision)
- [Query Syntax](#query-syntax)
- [Python Transactions](#python-transactions)
- [Upgrade a Database](#upgrade-a-database)
- [Shared Proof Storage](#shared-proof-storage)
- [Reproduce the Measurements](#reproduce-the-measurements)

For Python clients, use `from modellang_core import Database`.  The move from
`modellang_core.database` to `modellang_core.storage.database` requires no SQLite schema change
or database migration.

## Follow a Deduction Across Revisions

Run these from the project root after uv sync.  The supplied database already contains both imports.

```sh
db=examples/database/shared.modeldb
uv run model db history "$db" Routes
uv run model db storage "$db" Routes --at 2
uv run model db query "$db" 'SELECT ?end FROM Routes AS OF 1 WHERE A direct+ ?end'
uv run model db query "$db" 'SELECT ?end FROM Routes WHERE A direct+ ?end'
uv run model db why "$db" Routes 'A reachable D'
uv run model db plan "$db" 'SELECT ?end FROM Routes WHERE A reachable ?end'
```

The first query returns Routes.B and Routes.C.  In revision 2 the new connection from C to D also
makes Routes.D reachable.  The first rule turns a direct connection into a reachable pair.  The
onward rule extends that pair by one direct connection.  The why command traces a stored conclusion
to its supporting facts.  A query using direct+ computes paths on demand without adding facts to the
database.

For an explicitly denied fact, prefix the statement with `¬` in `db why`.  For example,
`'¬Handbook is_a Available'` traces the denial to its source row in the [structured results]
example.  A missing value supplies no such evidence.

Read the arrows as stored `direct` facts.  The dashed edge first appears in revision 2.  Starting at
A, `direct+` follows one or more edges, so D joins the answer without any new direct connection from
A to D.

```mermaid
flowchart LR
    A["A"] -->|direct| B["B"]
    B -->|direct| C["C"]
    C -.->|direct since revision 2| D["D"]
```

## Build and Recover a Database

Use new filenames for initialization, backup, and restore.

```sh
uv run model db init demo.modeldb
uv run model db import demo.modeldb examples/database/routes.model
uv run model db import demo.modeldb examples/database/extended.model --dry-run
uv run model db import demo.modeldb examples/database/extended.model
uv run model db export demo.modeldb Routes --at 1 > first.model
uv run model db export demo.modeldb Routes --format json > snapshot.json
uv run model db backup demo.modeldb saved.modeldb
uv run model db restore saved.modeldb copy.modeldb
uv run model db revert copy.modeldb Routes --at 1
```

Each import supplies a complete replacement for its scope.  Import multiple paths in one command for
an atomic batch.  An error rolls back the batch.  A dry run computes the proposed changes and rolls
them back.  Reverting creates a new revision, so version 2 remains available in the copy as well.

The default export returns the original root source.  Keep its dependencies available when importing
that file.  Use --format ir for linked intermediate representation or --format json for an
inspection snapshot with module sources and proof dependencies.  To transport every scope and
revision use backup and restore.  Import accepts MODEL source.

## Select a Revision

Use the per-scope `version` from `model db history`.  The global database `id` can differ.
Revisions start at 1.  A lookup for `--at 0` finds no revision.  The largest revision number SQLite
can store is 9,223,372,036,854,775,807.

For `query` and `plan`, choose either `AS OF N` in the statement or `--at` on the command line.
Omitting both selects the latest revision.  Only `--at` also accepts a timestamp.  In Python, pass
the version number or timestamp as `at` to `db.query` or `db.revision`.

A timestamp selects the highest version recorded at or before that instant.  Use `Z` for UTC or
supply a numeric offset.  The two timestamps below represent the same instant.  In the supplied
database, both queries select revision 1 and return `Routes.B` and `Routes.C`.

```sh
db=examples/database/shared.modeldb
uv run model db query "$db" 'SELECT ?end FROM Routes WHERE A direct+ ?end' --at 2026-12-21T03:17:27.440636Z
uv run model db query "$db" 'SELECT ?end FROM Routes WHERE A direct+ ?end' --at 2026-12-20T22:17:27.440636-05:00
```

Revision 2 becomes visible at `2026-12-21T03:17:27.444381Z`.  An instant before the first revision
returns a lookup error.  An invalid offset such as `+01:90` or a date outside years 1 through 9999
after conversion to UTC is rejected.  These rules also apply to `revert`, which requires `--at`.

## Query Syntax

Use `model db query DATABASE STATEMENT` to execute a request or `model db plan DATABASE STATEMENT`
to inspect its plan.  Both support the graph patterns below, [probability queries], and
[discovery queries].  The plan depends on the query type.

| Query | What `plan` returns |
| --- | --- |
| Graph `SELECT` | Ordered patterns, parameterized SQL, and the SQLite access plan |
| Probability `SELECT` | Candidate events and calculation steps, without evaluating their probabilities |
| `DISCOVER` | A description of how stored discoveries are filtered for the selected revision |

```ebnf
query = "SELECT", projection, "FROM", name, [ "AS OF", integer ],
        "WHERE", pattern, { ( "AND" | "∧" ), pattern },
        [ "AT", date | "DURING", date, "TO", date ],
        [ "ORDER BY", variable, [ "ASC" | "DESC" ] ], [ "LIMIT", integer ] ;
projection = "*" | "COUNT(*)" | variable, { ",", variable } ;
pattern = term, [ "has_a" ], predicate, [ "+" ], term ;
```

Query keywords can also be predicate names.  For a scope named `Map` with a relation called `and`
and a numeric attribute called `limit`, the following query finds up to five subjects linked to an
object whose limit is 2.

```sql
SELECT ?x FROM Map WHERE ?x and ?y AND ?y has_a limit 2 LIMIT 5
```

The first `and` names the relation.  The second joins two complete patterns.  Omitting `LIMIT 5`
removes the row cap and keeps the attribute test.  Position determines the meaning of each keyword.

A date clause follows the complete pattern.  For example, if a relation is named `at`, the query
`SELECT ?place FROM Map WHERE Alice at ?place AT 2024-01-01` uses the first `at` as the relation and
the second to select a day.  See [Time and context] for how valid time and revision selection work
together.

Variables begin with ?.  A repeated variable requires equality.  Use local names, import aliases, or
qualified names for constants.  Typed results retain namespace qualifiers.  Use is_a for class
membership and has_a before an attribute.  A relation with + follows one or more edges.  A cycle may
reach its starting point.  Recursive SQL uses UNION to discard repeated pairs.  Unknown facts give
no match and remain logically undecided.

```sql
SELECT ?s FROM Routes WHERE ?s is_a Stop
SELECT ?via, ?end FROM Routes WHERE A direct ?via AND ?via direct ?end ORDER BY ?end DESC LIMIT 5
SELECT COUNT(*) FROM Routes WHERE A reachable ?end
```

A graph query must bind at least one variable.  List each projected variable once or use `*` for all
variables in name order.  Projection removes duplicate rows.  By default, rows sort lexically in
projection order.  `ORDER BY` selects one projected variable as the primary key.  The remaining
columns break ties in ascending order.  `COUNT(*)` counts distinct complete bindings before `LIMIT`
and does not accept `ORDER BY`.

A graph query covers one linked scope and up to 32 patterns.  An explicit `LIMIT` must be between 1
and 1,000,000 for all three query types.  The graph planner considers bound terms, recursion, and
predicate counts.  Indexes support both subject and object lookups within a revision and predicate.

## Python Transactions

```python
from pathlib import Path
from modellang_core import Database

with Database(":memory:") as db:
    with db.transaction():
        for name in ("routes", "extended"):
            path = Path("examples/database") / f"{name}.model"
            db.load(path.read_text(encoding="utf8"), path)
    print(db.query("SELECT ?s FROM Routes WHERE A reachable ?s"))
```

An exception escaping the transaction rolls it back.  Keep write transactions short because SQLite
serializes writers.

## Upgrade a Database

Run these commands from the project root with an unused destination filename.

```sh
uv run model db migrate examples/database/routes.modeldb upgraded.modeldb
uv run model db history upgraded.modeldb
uv run model db storage upgraded.modeldb Routes --at 2
uv run model db query upgraded.modeldb 'SELECT ?end FROM Routes AS OF 1 WHERE A direct+ ?end'
uv run model db why upgraded.modeldb Routes 'A reachable D' --at 2
```

The example retains both original revision IDs and timestamps.  Revision 1 reaches B and C.
Revision 2 also reaches D.  Together they use 13 stored proof rows for 22 logical rows.  The report
counts rows, so a smaller count need not imply a smaller SQLite file.

MODEL reads a consistent snapshot of schema 1 or 2 and builds a separate schema 2 file.  Every scope
retains its source, module snapshots, linked intermediate representation, bindings, revision
metadata, and proof dependencies.  Each revision can share unchanged steps with the preceding
revision of that scope or a revert target.  The default can renumber independent steps to place
shared steps first.  Use `--keep-order` for exact ordinals and JSON export order.  This can reduce
sharing.  Backup remains the way to preserve the original schema.

In Python, call `db.migrate("upgraded.modeldb", keep_order=True)` outside a write transaction.  Pick
a new destination on a filesystem supporting hard links.  MODEL creates a temporary database in the
destination directory and links the completed file into place without overwriting an existing path.
Allow space for the new file and its transaction journal.  Keep the original until you have reviewed
the results.  Concurrent edits after the read snapshot begins are excluded, and on some SQLite
journal modes a long read can delay writers.

Migration checks SQLite integrity and foreign keys, replays stored Horn derivations, recomputes
closure from stored facts and rules, and compares revision records and proof dependencies before
publishing.  It trusts the stored intermediate representation and premise labels.  It does not
recompile source, resolve external imports, or repeat solver proofs.  Large histories can take time
because every revision is checked.

## Shared Proof Storage

New databases use schema 2.  In the supplied shared.modeldb example the second revision references
nine earlier rows and writes four new ones.  Use `db.storage("Routes", at=2)` in Python or the
storage command above to inspect a revision.  The original routes.modeldb remains a schema 1
compatibility example.  MODEL reads and writes schema 1 files using full snapshots.  Backup and
restore preserve the schema.  Use `migrate` to upgrade a copy.  Clients that support only schema 1
cannot open schema 2 databases.

The database stores assertions and their signed Horn closure.  Tentative statements and arbitrary
solver consequences remain outside that closure.  When rules, prior assertions, and their support
labels remain unchanged, each new fact triggers inference.  Removing facts, changing rules, moving
premise labels, or promoting conclusions to assertions can trigger a rebuild.  Use --rebuild to
force one.

Within one open Database connection, MODEL caches the last checked proof.  If the revision and
SQLite change counters still match, it verifies only the added steps against the checked prefix.
Rollback clears the cache.  Reopening the database or detecting another writer forces full replay on
reuse.  A standalone CLI import starts with an empty cache.  A batch of files in one command can
reuse checked steps.

Each revision references up to 32 groups of proof rows.  At the limit the next import writes a
complete proof to bound lookup cost.  Reverting references the earlier groups directly.  Source,
linked modules, intermediate representation, and bindings are still saved per revision.  Shared row
counts measure proof reuse, not the percentage of disk bytes saved.

## Reproduce the Measurements

Run `uv run model db benchmark --nodes 64 --repeat 7`.  The [recorded run] used Python 3.13.15 and
SQLite 3.53.1 on macOS.  Each trial added one connection to a 63-node chain.  MODEL checked that the
reopened and cached proofs matched and that the rebuilt closure contained the same facts.

| Operation | Median time |
| --- | ---: |
| Append on the same connection | 3.461 ms |
| Append after reopening | 12.257 ms |
| Forced rebuild | 21.228 ms |
| Indexed lookup | 0.070 ms |
| Recursive traversal | 0.330 ms |

The append wrote 64 of 2,079 proof rows and reused 2,015.  Timings exclude process startup and
opening the connection.  Results depend on graph shape, hardware, and cache state.

[recorded run]: ../../examples/database/benchmark.json
[discovery queries]: ../discovery/README.md#query-historical-discoveries
[structured results]: ../interop/README.md#structured-results
[Time and context]: ../logic/temporal.md
[probability queries]: ../math/probability.md#english-and-historical-queries
