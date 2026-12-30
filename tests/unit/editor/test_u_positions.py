"""
:mod:`tests.unit.editor.test_u_positions` module.

Check conversion between UTF-16 columns and Python string offsets.
"""

from typing import Self

from modellang_core.editor.positions import offset

# SECTION: TESTS


class TestEditorOffsets:
    """Exercise editor offsets."""

    def test_surrogate_pair(self: Self) -> None:
        """Keep UTF-16 positions inside a surrogate pair on its left edge."""
        assert [offset('a🚀b', i) for i in range(5)] == [0, 1, 1, 2, 3]


# !SECTION
