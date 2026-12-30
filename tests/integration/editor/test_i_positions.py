"""
:mod:`tests.integration.editor.test_i_positions` module.

Exercise editor positions requests on open buffers.
"""

from typing import Self

import pytest

from tests.support.editor import LINES, SOURCE, SQUARE, EditorSuite

# SECTION: TESTS


class TestPositions(EditorSuite):
    """Check positions behavior through language server requests."""

    filename = 'proof 🚀.model'
    source = SOURCE

    def test_navigation(self: Self) -> None:
        """Resolve definitions and references at the cursor."""
        assert self.diagnostics == []
        definition = self.request('definition', *SQUARE)
        assert definition['range']['start']['line'] == LINES.index('  - Square')
        assert 'Square' in self.request('hover', *SQUARE)['contents']['value']
        for include, count in [(True, 3), (False, 2)]:
            context = {'includeDeclaration': include}
            refs = self.request('references', *SQUARE, context=context)
            assert len(refs) == count
            assert (definition in refs) is include
        assert 'Square' in [s['name'] for s in self.request('documentSymbol')]
        with pytest.raises(NotImplementedError, match='textDocument/unknown'):
            self.request('unknown')

    def test_open_document_uri(self: Self) -> None:
        """Preserve the editor URI when the resolved path differs."""
        self.request('didClose')
        uri = self.path.as_uri().replace('file:///', 'file://localhost/')
        self.doc['uri'] = uri
        self.server.handle(
            'textDocument/didOpen',
            {'textDocument': {**self.doc, 'text': SOURCE}},
        )
        assert self.request('definition', *SQUARE)['uri'] == uri
        refs = self.request('references', *SQUARE, context={'includeDeclaration': True})
        assert {ref['uri'] for ref in refs} == {uri}
        assert self.request('rename', *SQUARE, newName='Tile')['changes'].keys() == {
            uri,
        }


# !SECTION
