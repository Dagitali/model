"""
:mod:`tests.unit.test_u_source_syntax` module.

Check lexical source positions before declarations are interpreted.
"""

from typing import Self

import pytest

from modellang_core import source_syntax, syntax

# SECTION: TESTS


class TestSourceSyntax:
    """Preserve the syntax API and the input's physical line numbers."""

    def test_bullets(self: Self) -> None:
        """Retain the line of a malformed item after valid entries."""
        (section,) = source_syntax.tree('items:\n  - First\n  Second\n').children
        items = source_syntax.bullets(section)
        assert next(items) == 'First'
        with pytest.raises(ValueError, match='line 3: expected a list item'):
            next(items)

    def test_indentation(self: Self) -> None:
        """Count blank lines and comments before malformed indentation."""
        with pytest.raises(ValueError, match='line 4: use two spaces'):
            source_syntax.tree('classes:\n# comment\n\n   - Tile\n')

    def test_nested_diagnostic(self: Self) -> None:
        """Keep the child's location when validating a whole declaration."""
        (section,) = source_syntax.tree('items:\n  - First\n').children
        with (
            pytest.raises(ValueError, match='^line 2: invalid item$'),
            section.locate_errors(),
        ):
            section.children[0].fail('invalid item')

    def test_tree(self: Self) -> None:
        """Keep a URI fragment while stripping a trailing comment."""
        assert syntax.Node is source_syntax.Node
        assert syntax.tree is source_syntax.tree
        root = source_syntax.tree('# heading\n\nuris:\n  A: <urn:test#A> # note\n')
        (section,) = root.children
        assert section.line == 3
        (item,) = section.children
        assert (item.text, item.line) == ('A: <urn:test#A>', 4)


# !SECTION
