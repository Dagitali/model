"""
:mod:`tests.unit.test_u_document` module.

Test citation targets and escaping of extracted text in generated MODEL source.
"""

import json
from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import document
from tests import EXAMPLES

# SECTION: TESTS


class TestDocumentCitations:
    """Check that passage references identify actual statements."""

    def test_conjecture_description_is_not_a_statement(self: Self) -> None:
        """Reject a citation when only the description matches its target."""
        source = (EXAMPLES / 'documents' / 'school.model').read_text(encoding='utf8')
        changed = source.replace(
            '    statement: Researcher(AdaLovelace)',
            '    description: Researcher(AdaLovelace)',
        )
        with pytest.raises(ValueError, match='citation target missing or changed'):
            document.citations(changed)


class TestDocumentQuoting:
    """Exercise document quoting."""

    def test_comment_delimiter(self: Self) -> None:
        """Escape comment markers while preserving the original text."""
        quoted: Callable[[str], str] = document.quoted
        source = 'note #1: "café"'
        encoded = quoted(source)
        assert '#' not in encoded
        assert json.loads(encoded) == source


# !SECTION
