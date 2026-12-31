"""
:mod:`tests.unit.test_u_execution` module.

Check request-local validation and shared command execution.
"""

from typing import Self
from unittest.mock import patch

from modellang_core import execution, run, v1
from modellang_core.cli.main import execute_commands
from modellang_core.editor.document import Doc
from modellang_core.language import validation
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

    def test_projection(self: Self) -> None:
        """Use the same validated Horn index for each projection."""
        query = '?x where ?x is_a Square'
        source = (EXAMPLES / 'negation.model').read_text(encoding='utf8')
        with patch(
            'modellang_core.language.validation.close',
            wraps=validation.close,
        ) as close:
            assert v1.select(query, source=source)['rows'] == [['Tile']]
            close.assert_called_once()
            assert v1.infer('select', query, source=source)['rows'] == [['Tile']]
            assert close.call_count == 2

    def test_query_name(self: Self) -> None:
        """Avoid overwriting existing queries with a temporary selection."""
        source = 'queries:\n  repl_query:\n  repl_query_:'
        result = execution.temporary(source, 'select', '?x where ?x is_a Square')
        assert result.splitlines()[1] == '  repl_query__:'


# !SECTION
