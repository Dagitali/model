"""
:mod:`tests.integration.interop.test_i_structured` module.

Trace imported facts through inference and stored explanations.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Database, v1
from modellang_core.interop.structured import from_cursor, import_data
from tests import EXAMPLES
from tests.support.cli import cli_output, invoke

# SECTION: CONSTANTS


ROWS = EXAMPLES / 'interop' / 'rows'
MAPPING = ROWS / 'mapping.json'


# !SECTION


# SECTION: TESTS


class TestStructured:
    """Exercise result sets through the public clients."""

    def test_cursor(self: Self) -> None:
        """Compare an executed query with its saved positional rows."""
        mapping = MAPPING.read_text()
        with closing(sqlite3.connect(':memory:')) as db:
            with pytest.raises(ValueError, match='result columns'):
                from_cursor(db.cursor(), mapping)
            cursor = db.execute(
                "SELECT 'Atlas' AS id, 42 AS pages, 0 AS digital, "
                "'Ada' AS author, 1 AS available "
                "UNION ALL SELECT 'Handbook', 80, 1, 'Sam', 0 "
                "UNION ALL SELECT 'Almanac', NULL, NULL, 'Ada', NULL",
            )
            assert from_cursor(cursor, mapping) == import_data(
                (ROWS / 'books.sql.json').read_text(),
                'sql',
                mapping,
            )

    def test_mapping_required(self: Self) -> None:
        """Reject missing or misplaced mapping options."""
        for args in [
            ('import', ROWS / 'books.csv'),
            ('import', '-', '--format', 'ttl', '--mapping', MAPPING),
        ]:
            code, output, error = invoke(*args)
            assert code == 2 and not output and '--mapping' in error
        with pytest.raises(SystemExit) as error_exit:
            invoke('import', '-', '--project', '--mapping', MAPPING)
        assert error_exit.value.code == 2

    @pytest.mark.parametrize(
        ('fmt', 'suffix'),
        [
            ('csv', 'csv'),
            ('json', 'json'),
            ('sql', 'sql.json'),
            ('sparql', 'sparql.json'),
        ],
    )
    def test_trace(
        self: Self,
        fmt: str,
        suffix: str,
        tmp_path: Path,
    ) -> None:
        """
        Distinguish false, denied, and absent facts in every format.

        Parameters
        ----------
        fmt : str
            Result format.
        suffix : str
            Example file suffix.
        tmp_path : Path
            Isolated database directory.
        """
        flags = ('--format', fmt) if fmt in ('sql', 'sparql') else ()
        source = cli_output(
            'import',
            ROWS / f'books.{suffix}',
            *flags,
            '--mapping',
            MAPPING,
        )
        for fact, status in [
            ('Atlas has_a digital false', 'PROVED'),
            ('Atlas writtenBy Ada', 'PROVED'),
            ('Handbook is_a Available', 'DISPROVED'),
            ('Almanac is_a Available', 'UNKNOWN'),
            ('Almanac has_a digital false', 'UNKNOWN'),
        ]:
            assert v1.infer('prove', fact, source=source)['status'] == status
        db = tmp_path / 'catalog.modeldb'
        with Database(db, create=True) as store:
            store.load(source)
        for fact, column, rows in [
            ('Atlas has_a pages 42', 'pages', [1]),
            ('¬Handbook is_a Available', 'available', [2]),
            ('Ada is_a Author', 'author', [1, 3]),
        ]:
            proof = json.loads(cli_output('db', 'why', db, 'Catalog', fact))
            evidence = proof[-1]['evidence'].values()
            assert {item['source'] for item in evidence} == {
                'urn:example:catalog:snapshot:1',
            }
            assert {item['citation'] for item in evidence} == {
                f'{fmt.upper()} row {row}, column {column}' for row in rows
            }


# !SECTION
