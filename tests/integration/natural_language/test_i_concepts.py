"""
:mod:`tests.integration.natural_language.test_i_concepts` module.

Check the concepts adapter through public imports and CLI commands.
"""

from typing import Self

from modellang_core import decode_concepts as decode
from modellang_core import encode_concepts as encode
from modellang_core import reasons
from tests import EXAMPLES
from tests.support.cli import cli_output

# SECTION: TESTS


class TestConceptsLanguage:
    """Preserve controlled wording and formal meaning across interfaces."""

    def test_english(self: Self) -> None:
        """Translate class descriptions into English."""
        text = (EXAMPLES / 'concepts' / 'classes.txt').read_text(encoding='utf-8')
        source = encode(text, 'Shapes')
        explanation = reasons(source)
        assert 'Shapes.ABCD is a Shapes.Quadrilateral because' in explanation
        assert cli_output('reason', '-', source=source) == explanation + '\n'
        assert 'Every Square is a Rectangle.' in decode(source)
        cli_output('roundtrip', '-', source=source)


# !SECTION
