"""
:mod:`tests.unit.test_u_cli` module.

Test command-line diagnostics and exit codes.
"""

from typing import Self

import pytest

from modellang_core.cli import main

# SECTION: TESTS


class TestCommandLine:
    """Exercise the command line."""

    def test_unknown_help_command(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Direct unsupported help requests to the documented option.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured command output and diagnostics.
        """
        assert main(['help']) == 2
        output, error = capsys.readouterr()
        assert output == ''
        assert 'model --help' in error


# !SECTION
