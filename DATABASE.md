<!--
DATABASE.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for existing database bookmarks and Python clients.

Maintainer Notes
- Keep database instructions in the storage guide.
-->

# MODEL Knowledge Databases

The [database guide] now lives under `docs/storage/`.  See [revision selection], [query syntax], and
[database upgrades] for commands and examples.

Python clients can continue to use `from modellang_core import Database`.  If you imported the
implementation directly from `modellang_core.database`, switch to the public import.  Moving the
Python modules does not change the SQLite schema or require a database upgrade.

[database guide]: docs/storage/README.md
[query syntax]: docs/storage/README.md#query-syntax
[revision selection]: docs/storage/README.md#select-a-revision
[database upgrades]: docs/storage/README.md#upgrade-a-database
