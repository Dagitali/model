"""
:mod:`tests.unit.test_u_document` module.

Test escaping of extracted text in generated MODEL source.
"""

import json
from collections.abc import Callable
from typing import Self

from modellang_core import document

# SECTION: TESTS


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
