"""
:mod:`tests.unit.runtime.test_u_execution` module.

Keep public command aliases and avoid repeated validation.
"""

from typing import Self
from unittest.mock import patch

from modellang_core import run
from modellang_core.cli.main import execute_commands
from modellang_core.editor.document import Doc
from modellang_core.language import validation
from modellang_core.runtime import execution
from tests import EXAMPLES

# SECTION: TESTS


class TestExecution:
    """Keep public command aliases and avoid repeated validation."""

    def test_editor_buffer(self: Self) -> None:
        """Validate once per diagnostic request and observe later edits."""
        path = EXAMPLES / 'proofs/squares.model'
        source = path.read_text(encoding='utf8')
        with patch(
            'modellang_core.language.validation.parse',
            wraps=validation.parse,
        ) as parse:
            assert Doc(path, source).diagnostics() == []
            parse.assert_called_once_with(source, path)
            changed = source.replace('  - Rectangle\n', '')
            diagnostics = Doc(path, changed).diagnostics()
            assert diagnostics[0]['code'] == 'E001'
            assert parse.call_count == 2

    def test_exports(self: Self) -> None:
        """Retain existing public and CLI imports."""
        assert run is execution.run
        assert execute_commands is execution.execute_commands


# !SECTION
