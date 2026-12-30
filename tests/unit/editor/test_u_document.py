"""
:mod:`tests.unit.editor.test_u_document` module.

Check editor document behavior.
"""

from pathlib import Path
from typing import Self

from modellang_core.editor.document import Doc

# SECTION: TESTS


class TestEditorDocument:
    """Exercise the editor document contract."""

    def test_position(self: Self) -> None:
        """Translate UTF-16 cursor positions in an unsaved document."""
        doc = Doc(Path('sample.model'), '# 🚀ABC')
        assert doc.position({'line': 0, 'character': 4}) == (0, '# 🚀ABC', 3)


# !SECTION
