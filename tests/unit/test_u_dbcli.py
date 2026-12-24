"""
:mod:`tests.unit.test_u_dbcli` module.

Test database creation through the command-line interface.
"""

import json
from pathlib import Path
from typing import Self

import pytest

from modellang_core.dbcli import command

# SECTION: TESTS


class TestDatabaseCommand:
    """Exercise database commands."""

    def test_create_database(
        self: Self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report the requested database path on creation.

        Parameters
        ----------
        tmp_path : Path
            Directory isolated to this test.
        capsys : pytest.CaptureFixture[str]
            Captured command output and diagnostics.
        """
        path = tmp_path / 'new store.modeldb'
        assert (
            command(  # type: ignore[no-untyped-call]
                ['init', str(path)],
            )
            == 0
        )
        assert path.is_file()
        assert json.loads(capsys.readouterr().out) == {'created': str(path)}


# !SECTION
