"""
:mod:`tests.integration.logic.test_i_modal_language` module.

Check controlled modal English through the public API and CLI.
"""

from typing import Self

import pytest

from modellang_core import decode_modal, encode_modal
from tests.support.cli import cli_output, invoke_json

# SECTION: TESTS


class TestModalLanguage:
    """Check modal translation and rejection of unsupported sentences."""

    def test_english(self: Self) -> None:
        """Translate controlled modal sentences."""
        assert encode_modal('Alice might be a teacher.') == '◇Teacher(Alice)'
        with pytest.raises(ValueError, match='outside modal English'):
            encode_modal('Alice is probably a teacher.')
        with pytest.raises(ValueError, match='outside the reversible'):
            decode_modal('P ∧ Q')

    def test_modal_translation(self: Self) -> None:
        """Preserve negation of a named proposition across all CLI forms."""
        text = 'It is not the case that Cloudy.'
        assert cli_output('modal', 'encode', text) == '¬Cloudy\n'
        assert cli_output('modal', 'decode', '¬Cloudy') == text + '\n'
        assert invoke_json(dict, 'modal', 'roundtrip', text) == {
            'formula': '¬Cloudy',
            'english': text,
            'verified': True,
        }


# !SECTION
