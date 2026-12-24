"""
:mod:`tests.unit.conftest` module.

Provide isolated paths, source layouts and database states for unit tests.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from modellang_core.database import Database

# SECTION: FIXTURES


@pytest.fixture(name='module_path')
def module_path_fixture(tmp_path: Path) -> Path:
    """
    Locate a root module next to its temporary dependencies.

    Parameters
    ----------
    tmp_path : Path
        Directory unique to this test case.

    Returns
    -------
    Path
        Source location for resolving sibling imports.
    """
    return tmp_path / 'main.model'


@pytest.fixture(name='orphaned_database')
def orphaned_database_fixture() -> Iterator[Database]:
    """
    Simulate a damaged reference in an isolated SQLite store.

    Yields
    ------
    Database
        Structurally valid database with one missing parent row.
    """
    with Database(':memory:') as db:
        db.conn.executescript("""
            CREATE TABLE parent (id INTEGER PRIMARY KEY);
            CREATE TABLE child (parent_id INTEGER REFERENCES parent(id));
            PRAGMA foreign_keys=OFF;
            INSERT INTO child VALUES (1);
            PRAGMA foreign_keys=ON;
        """)
        assert db.conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert db.conn.execute('PRAGMA foreign_key_check').fetchone()[0] == 'child'
        yield db


@pytest.fixture(
    name='table_layout',
    params=(False, True),
    ids=('blocks', 'tables'),
)
def table_layout_fixture(request: pytest.FixtureRequest) -> bool:
    """
    Select a native serialization layout.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Current layout parameter.

    Returns
    -------
    bool
        True for tables and False for indented blocks.
    """
    return bool(request.param)


# !SECTION
