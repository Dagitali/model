"""
:mod:`tests.integration.test_i_workbench` module.

Test editor sessions for interactive proofs.

Notes
-----
Exercise stale requests, unsaved buffers and export of incomplete proofs.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Self

import pytest

from modellang_core.kernel import replay
from tests.support.editor import EditorSuite

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'
SOURCE = (D / 'construct/geometry.model').read_text()


# !SECTION


# SECTION: TESTS


class TestWorkbench(EditorSuite):
    """Exercise editor sessions for interactive proofs."""

    filename = 'main.model'
    source = SOURCE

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
        self.open(
            (D / 'analogy/incomplete.model').read_text(encoding='utf-8'),
            self.root / 'education.model',
        )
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
