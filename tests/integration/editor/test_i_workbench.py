"""
:mod:`tests.integration.editor.test_i_workbench` module.

Test editor sessions for interactive proofs.

Notes
-----
Exercise stale requests, unsaved buffers, and export of incomplete proofs.
"""

from collections.abc import Mapping
from typing import Any, Self

import pytest

from modellang_core.kernel import replay
from tests import EXAMPLES
from tests.support.editor import EditorSuite

# SECTION: CONSTANTS


SOURCE = (EXAMPLES / 'construct/geometry.model').read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


class TestWorkbench(EditorSuite):
    """Exercise editor sessions for interactive proofs."""

    filename = 'main.model'
    source = SOURCE

    # SECTION: INSTANCE METHODS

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
        revision = state['revision'] if state is not None else None
        response = self.request(
            'model/construct',
            action=op,
            revision=revision,
            number=number,
        )
        assert isinstance(response, dict)
        return response

    # !SECTION

    # SECTION: TESTS

    def test_cannot_export_early(self: Self) -> None:
        """Prevent export before the proof is complete."""
        state = self.action()
        with pytest.raises(ValueError, match='unfinished proof'):
            self.action('export', state)

    def test_close(self: Self) -> None:
        """Close an editor proof session."""
        self.action()
        assert self.server.workbench.sessions
        self.request('didClose')
        assert not self.server.workbench.sessions

    def test_full_proof(self: Self) -> None:
        """Complete a proof through editor requests."""
        state = self.action('hint', self.action())
        assert state['hint']['remaining'] == 3
        state = self.action('apply', state, 2)
        assert 'Rhombus' in state['context'][-1]['statement']
        state = self.action('undo', state)
        assert len(state['context']) == 1
        for goal, steps in enumerate((3, 1), start=1):
            state = self.action('focus', state, goal)
            for remaining in range(steps, 0, -1):
                state = self.action('hint', state)
                assert state['hint']['remaining'] == remaining
                state = self.action('apply', state, state['hint']['number'])
            assert state['goals'][goal - 1]['done']
        assert state['complete']
        assert len(replay(self.action('export', state))['claims']) == 2

    def test_graph_buffers(self: Self) -> None:
        """Use unsaved buffers in graph views."""
        stale = self.doc
        self.change(SOURCE.replace('Square', 'TileShape'))
        html = self.request('model/graph')
        assert 'TileShape' in html
        with pytest.raises(ValueError, match='document changed'):
            self.request('model/graph', document=stale)

    @pytest.mark.parametrize(('op', 'number'), [('focus', None), ('apply', False)])
    def test_invalid_choice(
        self: Self,
        op: str,
        number: int | None,
    ) -> None:
        """
        Reject missing or boolean choices without consuming the revision.

        Parameters
        ----------
        op : str
            Action requiring a choice.
        number : int or None
            Invalid selection supplied by the client.
        """
        initial = self.action()
        with pytest.raises(ValueError, match='choice number or name'):
            self.action(op, initial, number)
        assert self.action('hint', initial)['context'] == initial['context']

    def test_overlay_analogy(self: Self) -> None:
        """Use buffer overlays in analogy requests."""
        directory = EXAMPLES / 'analogy'
        for name in ('ecology.model', 'education.model'):
            (self.root / name).write_bytes((directory / name).read_bytes())
        self.open(
            (directory / 'incomplete.model').read_text(encoding='utf-8'),
            self.root / 'education.model',
        )
        self.change((directory / 'transfer.model').read_text(encoding='utf8'))
        html = self.request('model/graph')
        assert '"status": "BLOCKED"' in html
        assert any(d.get('code') == 'proof-blocked' for d in self.diagnostics)

    def test_reset(self: Self) -> None:
        """Keep a rejected action recoverable and reset all proof progress."""
        initial = self.action()
        updated = self.action('apply', initial, 1)
        assert updated['context'] != initial['context']
        with pytest.raises(ValueError, match='unknown proof action'):
            self.action('invalid', updated)
        reset = self.action('reset', updated)
        assert reset['revision'] > updated['revision']
        assert reset == initial | {'revision': reset['revision']}

    def test_stale(self: Self) -> None:
        """Reject stale session requests."""
        initial = self.action()
        updated = self.action('apply', initial, 1)
        with pytest.raises(ValueError, match='Proof context changed'):
            self.action('apply', initial, 1)
        self.change(SOURCE + '\n# updated')
        with pytest.raises(ValueError, match='Proof context changed'):
            self.action('apply', updated, 1)
        assert len(self.action()['context']) == 1

    def test_unknown_clears(self: Self) -> None:
        """Clear obsolete results for unresolved goals."""
        self.change(
            'ontology: Review\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Circle\n',
        )
        warnings = self.diagnostics
        assert any(
            d.get('code') == 'proof-unknown' and d['severity'] == 2 for d in warnings
        )
        self.change(SOURCE)
        assert self.diagnostics == []

    # !SECTION


# !SECTION
