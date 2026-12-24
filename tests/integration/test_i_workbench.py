"""
:mod:`tests.integration.test_i_workbench` module.

Test editor sessions for interactive proofs.

Notes
-----
Exercise stale requests, unsaved buffers and export of incomplete proofs.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Self, TypedDict

import pytest

from modellang_core.kernel import replay
from modellang_core.server import Server

# SECTION: TYPES


class DocumentRef(TypedDict):
    """Identify an open document and its current revision."""

    uri: str
    version: int


# !SECTION


# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'
SOURCE = (D / 'construct/geometry.model').read_text()


# !SECTION


# SECTION: TESTS


class TestWorkbench:
    """Exercise editor sessions for interactive proofs."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Create a language server for proof session requests.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.root = tmp_path.resolve()
        self.notes: list[dict[str, Any]] = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.doc = self.open('main.model', SOURCE)

    def open(
        self: Self,
        name: str,
        text: str,
    ) -> DocumentRef:
        """
        Open a source buffer and obtain its document reference.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        text : str
            Source text to interpret.

        Returns
        -------
        DocumentRef
            Document reference for subsequent requests.
        """
        doc: DocumentRef = dict(uri=(self.root / name).as_uri(), version=1)
        self.server.handle(
            'textDocument/didOpen',
            dict(textDocument=dict(doc, text=text)),
        )
        return doc

    def change(
        self: Self,
        text: str,
    ) -> None:
        """
        Replace the active document buffer.

        Parameters
        ----------
        text : str
            Source text to interpret.
        """
        self.doc['version'] += 1
        self.server.handle(
            'textDocument/didChange',
            dict(textDocument=self.doc, contentChanges=[dict(text=text)]),
        )

    def action(
        self: Self,
        op: str = 'open',
        state: Mapping[str, object] | None = None,
        number: int | None = None,
    ) -> dict[str, Any]:
        """
        Send a construction action with the requested proof state.

        Parameters
        ----------
        op : str, optional
            Operation or operator to apply.
        state : dict, optional
            Client state from a previous proof request.
        number : int, optional
            Step or goal selected by the action.

        Returns
        -------
        dict
            Language server response to the proof action.
        """
        response = self.server.handle(
            'model/construct',
            dict(
                textDocument=self.doc,
                action=op,
                revision=state and state['revision'],
                number=number,
            ),
        )

        assert isinstance(response, dict)
        return response

    def test_graph_buffers(self: Self) -> None:
        """Use unsaved buffers in graph views."""
        self.change(SOURCE.replace('Square', 'TileShape'))
        html = self.server.handle('model/graph', dict(textDocument=self.doc))
        assert 'TileShape' in html
        with pytest.raises(ValueError):
            self.server.handle(
                'model/graph',
                dict(textDocument=dict(self.doc, version=1)),
            )

    def test_full_proof(self: Self) -> None:
        """Complete a proof through editor requests."""
        state = self.action()
        state = self.action('hint', state)
        assert state['hint']['remaining'] == 3
        state = self.action('apply', state, 2)
        assert 'Rhombus' in state['context'][-1]['statement']
        state = self.action('undo', state)
        assert len(state['context']) == 1
        for i in [1, 2]:
            state = self.action('focus', state, i)
            while not state['goals'][i - 1]['done']:
                state = self.action('hint', state)
                state = self.action('apply', state, state['hint']['number'])
        assert state['complete']
        assert len(replay(self.action('export', state))['claims']) == 2

    def test_stale(self: Self) -> None:
        """Reject stale session requests."""
        s = self.action()
        s2 = self.action('apply', s, 1)
        with pytest.raises(ValueError):
            self.action('apply', s, 1)
        self.change(SOURCE + '\n# updated')
        with pytest.raises(ValueError):
            self.action('apply', s2, 1)
        assert len(self.action()['context']) == 1

    def test_close(self: Self) -> None:
        """Close an editor proof session."""
        self.action()
        self.server.handle('textDocument/didClose', dict(textDocument=self.doc))
        assert not self.server.workbench.sessions

    def test_unknown_clears(self: Self) -> None:
        """Clear obsolete results for unresolved goals."""
        self.change(
            'ontology: Review\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Circle\n',
        )
        warnings = self.notes[-1]['params']['diagnostics']
        assert any(
            d.get('code') == 'proof-unknown' and d['severity'] == 2 for d in warnings
        )
        self.change(SOURCE)
        assert not [
            d
            for d in self.notes[-1]['params']['diagnostics']
            if d.get('code', '').startswith('proof-')
        ]

    def test_overlay_analogy(self: Self) -> None:
        """Use buffer overlays in analogy requests."""
        for name in ('ecology.model', 'education.model'):
            (self.root / name).write_text((D / 'analogy' / name).read_text())
        self.open('education.model', (D / 'analogy/incomplete.model').read_text())
        self.change((D / 'analogy/transfer.model').read_text())
        html = self.server.handle('model/graph', dict(textDocument=self.doc))
        assert '"status": "BLOCKED"' in html
        assert any(
            d.get('code') == 'proof-blocked'
            for event in self.notes
            for d in event['params']['diagnostics']
        )

    def test_cannot_export_early(self: Self) -> None:
        """Prevent export before the proof is complete."""
        with pytest.raises(ValueError):
            self.action('export', self.action())


# !SECTION
