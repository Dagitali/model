"""
:mod:`tests.integration.editor.test_i_document` module.

Exercise editor document requests on open buffers.
"""

import io
from typing import Self
from unittest.mock import patch

from tests import EXAMPLES
from tests.support.editor import (
    LIBRARY,
    LINES,
    SOURCE,
    EditorSuite,
)

# SECTION: TESTS


class TestDocument(EditorSuite):
    """Check document behavior through language server requests."""

    filename = 'proof 🚀.model'
    source = SOURCE

    def test_diagnostics(self: Self) -> None:
        """Refresh diagnostics after buffer changes."""
        self.change(SOURCE.replace('is_a Square', 'is_a Hexagon'))
        assert self.diagnostics[0]['severity'] == 1
        self.notes.clear()
        self.server.handle('workspace/didChangeWatchedFiles', {'changes': []})
        assert self.diagnostics[0]['severity'] == 1
        self.notes.clear()
        self.change(SOURCE, 1)
        assert not self.notes
        assert 'Hexagon' in self.server.buffers[self.path]
        self.change(SOURCE, 3)
        assert self.diagnostics == []
        self.request('didSave')
        assert self.server.buffers[self.path] == SOURCE
        self.request('didClose')
        assert not self.server.buffers

    def test_disproved_goal(self: Self) -> None:
        """Keep opposite verdicts and diagnostics on the correct goals."""
        text = (EXAMPLES / 'negation.model').read_text(encoding='utf8')
        text = text.replace('  - ¬Tile is_a Circle', '  - Tile is_a Circle')
        self.change(text)
        line = text.splitlines().index('  - Tile is_a Circle')
        first, second = self.request('model/proofs')
        assert (first['line'], first['status']) == (line, 'DISPROVED')
        assert (second['line'], second['status']) == (line + 1, 'PROVED')
        assert first['detail'].startswith('DISPROVED Tile is a Circle')
        assert 'DISPROVED' not in second['detail']
        (error,) = self.diagnostics
        assert (error['code'], error['severity']) == ('proof-disproved', 1)
        assert error['range']['start']['line'] == line

    def test_lenses(self: Self) -> None:
        """Display proof outcomes above their declarations."""
        with patch(
            'modellang_core.editor.document.execute_prepared',
            side_effect=ValueError('invalid proof'),
        ):
            assert self.request('codeLens') == []
        lens = self.request('codeLens')[0]
        declaration = LINES.index('  square_is_quadrilateral:')
        assert lens['range']['start']['line'] == declaration
        assert lens['command']['command'] == 'model.explore'
        assert 'PROVED' in lens['command']['title']
        proofs = self.request('model/proofs')
        assert 'Every square is a rectangle' in proofs[0]['detail']
        self.change((EXAMPLES / 'semantics/campus.model').read_text(encoding='utf-8'))
        titles = [row['command']['title'] for row in self.request('codeLens')]
        assert [title.split()[0] for title in titles] == ['PROVED', 'UNKNOWN']

    def test_lens_order(self: Self) -> None:
        """Match named and anonymous goals and ignore surplus solver output."""
        self.change(
            SOURCE + 'individuals:\n  - Tile\nproofs:\n  - Tile is_a Rectangle\n',
        )
        transcript = (
            'MODEL\nUNKNOWN Tile is_a Rectangle\n'
            'PROVED square_is_quadrilateral\nUNKNOWN Extra'
        )
        with (
            patch('modellang_core.editor.document.execute_prepared'),
            patch(
                'modellang_core.editor.document.io.StringIO',
                return_value=io.StringIO(transcript),
            ),
        ):
            results = self.request('model/proofs')
        assert [row['goal'] for row in results] == [
            'square_is_quadrilateral',
            'Tile is_a Rectangle',
        ]
        assert results[0]['line'] < results[1]['line']

    def test_mixed_declarations(self: Self) -> None:
        """Keep list-valued instance entries out of the symbol index."""
        self.change(LIBRARY + '\ninstances:\n  Crate: [A, B]')
        symbols = self.request('documentSymbol')
        assert [item['name'] for item in symbols] == ['Box']
        assert symbols[0]['location']['range']['start']['line'] == 3

    def test_propositions(self: Self) -> None:
        """Complete XOR and show the first proof without the report header."""
        text = (EXAMPLES / 'logic/propositions.model').read_text(encoding='utf8')
        self.change(text)
        first = self.request('model/proofs')[0]
        assert first['detail'].startswith('PROVED theorem ModusPonens.conclusion')
        line = r'  parity: P \xor'
        self.change(text + line)
        (option,) = self.request('completion', text.count('\n'), len(line))
        assert option['textEdit']['newText'] == '⊕'

    def test_provenance(self: Self) -> None:
        """Resolve identifiers in statements but ignore citation text."""
        source = (EXAMPLES / 'interop/geometry.model').read_text(encoding='utf-8')
        self.change(
            source.replace('Geometry worksheet, exercise 1', 'RegularQuadrilateral'),
        )
        lines = source.splitlines()
        statement = lines.index('    statement: S is_a RegularQuadrilateral')
        citation = lines.index('    citation: Geometry worksheet, exercise 1')
        target = self.request('definition', statement, len('    statement: S is_a '))
        assert target['range']['start']['line'] == lines.index(
            '  - RegularQuadrilateral',
        )
        assert self.request('definition', citation, len('    citation: ')) is None

    def test_strategies(self: Self) -> None:
        """Expose proof strategies in the editor."""
        self.change((EXAMPLES / 'proofs/strategies.model').read_text(encoding='utf-8'))
        assert len(self.request('codeLens')) == 7
        rows = self.request('model/proofs')
        assert 'Base case' in rows[1]['detail']


# !SECTION
