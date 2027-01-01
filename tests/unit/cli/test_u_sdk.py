"""
:mod:`tests.unit.cli.test_u_sdk` module.

Check SDK argument handling and terminal stream selection.
"""

import sys
from io import BytesIO, StringIO, TextIOWrapper
from typing import Self
from unittest.mock import patch

from modellang_core.cli.sdk import command

# SECTION: TESTS


class TestSdk:
    """Keep SDK requests separate from parser diagnostics."""

    def test_interactive(self: Self) -> None:
        """Keep the input available after help and an invalid option."""
        with (
            patch('sys.stdin', StringIO('{}\n')) as source,
            patch('sys.stdout', StringIO()) as output,
            patch('sys.stderr', StringIO()) as error,
            patch('modellang_core.cli.sdk.serve') as serve,
        ):
            assert command(['--help']) == 0
            assert 'usage: model sdk' in output.getvalue()
            assert not error.getvalue()
            help_text = output.getvalue()
            assert command(['--invalid']) == 2
            assert '--invalid' in error.getvalue()
            assert output.getvalue() == help_text
            serve.assert_not_called()
            assert command([]) == 0
            serve.assert_called_once_with(source, output)

    def test_standard_input(self: Self) -> None:
        """Prefer the byte stream so the transport can validate UTF-8."""
        with (
            patch('sys.stdin', TextIOWrapper(BytesIO())) as source,
            patch('modellang_core.cli.sdk.serve') as serve,
        ):
            assert command([]) == 0
            serve.assert_called_once_with(source.buffer, sys.stdout)


# !SECTION
