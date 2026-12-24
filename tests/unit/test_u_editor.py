"""
:mod:`tests.unit.test_u_editor` module.

Test conversion of UTF-16 cursor positions to Python offsets.
"""

from typing import Self

from modellang_core.editor import offset

# SECTION: TESTS


class TestEditorOffsets:
    """Exercise editor offsets."""

    def test_surrogate_pair(self: Self) -> None:
        """Keep UTF-16 positions inside a surrogate pair on its left edge."""
        assert [offset('a🚀b', i) for i in range(5)] == [0, 1, 1, 2, 3]


# !SECTION
