"""
:mod:`tests.unit.language.test_u_source` module.

Check lexical source positions before declarations are interpreted.
"""

from typing import Self

import pytest

from modellang_core.language import source, syntax

# SECTION: TESTS


class TestSourceSyntax:
    """Preserve the syntax API and the input's physical line numbers."""

    def test_bullets(self: Self) -> None:
        """Retain the line of a malformed item after valid entries."""
        (section,) = source.tree('items:\n  - First\n  Second\n').children
        items = source.bullets(section)
        assert next(items) == 'First'
        with pytest.raises(ValueError, match='line 3: expected a list item'):
            next(items)

    def test_indentation(self: Self) -> None:
        """Count blank lines and comments before malformed indentation."""
        with pytest.raises(ValueError, match='line 4: use two spaces'):
            source.tree('classes:\n# comment\n\n   - Tile\n')

    def test_legacy_header(self: Self) -> None:
        """Use the first statement after comments and blank lines."""
        assert source.is_legacy('# comment\r\n\r\n  ontology T. # header')
        assert not source.is_legacy('# ontology T.\nontology: T\n')
        assert not source.is_legacy('  # empty\n')

    def test_nested_diagnostic(self: Self) -> None:
        """Keep the child's location when validating a whole declaration."""
        (section,) = source.tree('items:\n  - First\n').children
        with (
            pytest.raises(ValueError, match='^line 2: invalid item$'),
            section.locate_errors(),
        ):
            section.children[0].fail('invalid item')

    def test_tree(self: Self) -> None:
        """Keep a URI fragment while stripping a trailing comment."""
        assert syntax.Node is source.Node
        assert syntax.tree is source.tree
        root = source.tree('# heading\n\nuris:\n  A: <urn:test#A> # note\n')
        (section,) = root.children
        assert section.line == 3
        (item,) = section.children
        assert (item.text, item.line) == ('A: <urn:test#A>', 4)


# !SECTION
