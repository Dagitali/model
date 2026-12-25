"""
:mod:`tests.unit.test_u_main` module.

Test the package entry point and CLI exit status.
"""

import runpy
from typing import Self
from unittest.mock import patch

import pytest

# SECTION: TESTS


class TestModuleEntryPoint:
    """Exercise the module entry point."""

    def test_cli_exit_status(self: Self) -> None:
        """Propagate the CLI status when Python runs the package."""
        with (
            patch('modellang_core.cli.main', return_value=2) as main,
            pytest.raises(SystemExit) as exc,
        ):
            runpy.run_module('modellang_core.__main__', run_name='__main__')
        main.assert_called_once_with()
        assert exc.value.code == 2


# !SECTION
