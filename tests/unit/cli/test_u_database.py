"""
:mod:`tests.unit.cli.test_u_database` module.

Test database creation through the command-line interface.
"""

from typing import Self

from tests.support.cli import cli_error, invoke_json
from tests.support.workspace import FileSuite

# SECTION: TESTS


class TestDatabaseCommand(FileSuite):
    """Exercise database commands."""

    filename = 'new store.modeldb'

    def test_create_database(self: Self) -> None:
        """Report the requested database path on creation."""
        assert invoke_json(dict, 'db', 'init', self.path) == {'created': str(self.path)}
        assert self.path.is_file()
        assert self.path.name in cli_error('db', 'init', self.path)


# !SECTION
