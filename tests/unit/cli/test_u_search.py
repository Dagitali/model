"""
:mod:`tests.unit.cli.test_u_search` module.

Check proof search exit codes and output channels.
"""

import json
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli.search import command

# SECTION: TESTS


class TestSearchCommand:
    """Keep unsuccessful searches distinct from input errors."""

    @pytest.mark.parametrize(
        ('status', 'expected'),
        [('PROVED', 0), ('UNKNOWN', 1), ('REFUTED', 1)],
    )
    def test_json(
        self: Self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        status: str,
        expected: int,
    ) -> None:
        """
        Report the original verdict without mixing in terminal output.

        Parameters
        ----------
        tmp_path : Path
            Temporary input directory.
        capsys : pytest.CaptureFixture
            Captured standard output and error streams.
        status : str
            Verdict from the search engine.
        expected : int
            Expected process exit code.
        """
        path = tmp_path / 'goal.model'
        path.write_text('source', encoding='utf8')
        rows = [{'status': status}]
        with patch(
            'modellang_core.cli.search.search_proofs',
            return_value=rows,
        ) as search:
            assert command([str(path), '--budget', '1', '--json']) == expected
        search.assert_called_once_with('source', path, goal=None, budget=1)
        output = capsys.readouterr()
        assert json.loads(output.out) == rows
        assert not output.err


# !SECTION
