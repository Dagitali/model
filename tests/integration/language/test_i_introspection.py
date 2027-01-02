"""
:mod:`tests.integration.language.test_i_introspection` module.

Keep editor hints and offline language metadata aligned.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

from modellang_core.editor.document import Doc
from modellang_core.editor.workspace import MATH, Workspace
from tests.support.cli import cli_output, invoke_json

# SECTION: TESTS


class TestIntrospection:
    """Compare the editor, guide, grammar, and schema."""

    def test_editor(self: Self) -> None:
        """Use the same operator spelling and grammar in both clients."""
        with patch('socket.socket.connect', side_effect=AssertionError('network')):
            signature = invoke_json(dict, 'signature', 'implies')
            assert (
                invoke_json(dict, 'guide', 'logic', '--json')['signature'] == signature
            )
            assert invoke_json(dict, 'signature', '->') == signature
            assert (
                signature['engines'][0] in invoke_json(dict, 'capabilities')['engines']
            )
            text = cli_output('guide', 'logic')
            assert all(alias in text for alias in signature['aliases'])
        assert MATH['implies'] == signature['symbol']
        grammar = cli_output('grammar')
        assert invoke_json(dict, 'guide', 'logic', '--json')['grammar'] in grammar
        assert invoke_json(dict, 'schema')['type'] == 'object'
        assert invoke_json(dict, 'grammar', '--json')['format'] == 'EBNF'
        doc = Doc(Path('sample.model'), '')
        options = Workspace().complete(doc, dict(line=0, character=0))
        detail = next(item['detail'] for item in options if item['label'] == 'classes')
        assert detail.startswith('classes =') and detail in grammar


# !SECTION
