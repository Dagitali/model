"""
:mod:`tests.test_workbench` module.

Test editor sessions for interactive proofs.

Notes
-----
Exercise stale requests, unsaved buffers and export of incomplete proofs.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core.kernel import replay
from modellang_core.server import Server

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples'
SOURCE = (D / 'construct/geometry.model').read_text()


# !SECTION


# SECTION: TESTS


class WorkbenchTests(TestCase):
    """Exercise editor sessions for interactive proofs."""

    def setUp(self):
        """Create a language server for proof session requests."""
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.notes = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.doc = self.open('main.model', SOURCE)

    def open(self, name, text):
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
        object
            Document reference for subsequent requests.
        """
        doc = dict(uri=(self.root / name).as_uri(), version=1)
        self.server.handle(
            'textDocument/didOpen',
            dict(textDocument=dict(doc, text=text)),
        )
        return doc

    def change(self, text):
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

    def action(self, op='open', state=None, number=None):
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
        object
            Language server response to the proof action.
        """
        return self.server.handle(
            'model/construct',
            dict(
                textDocument=self.doc,
                action=op,
                revision=state and state['revision'],
                number=number,
            ),
        )

    def test_graph_buffers(self):
        """Use unsaved buffers in graph views."""
        self.change(SOURCE.replace('Square', 'TileShape'))
        html = self.server.handle('model/graph', dict(textDocument=self.doc))
        self.assertIn('TileShape', html)
        with self.assertRaises(ValueError):
            self.server.handle(
                'model/graph',
                dict(textDocument=dict(self.doc, version=1)),
            )

    def test_full_proof(self):
        """Complete a proof through editor requests."""
        state = self.action()
        state = self.action('hint', state)
        self.assertEqual(state['hint']['remaining'], 3)
        state = self.action('apply', state, 2)
        self.assertIn('Rhombus', state['context'][-1]['statement'])
        state = self.action('undo', state)
        self.assertEqual(len(state['context']), 1)
        for i in [1, 2]:
            state = self.action('focus', state, i)
            while not state['goals'][i - 1]['done']:
                state = self.action('hint', state)
                state = self.action('apply', state, state['hint']['number'])
        self.assertTrue(state['complete'])
        self.assertEqual(len(replay(self.action('export', state))['claims']), 2)

    def test_stale(self):
        """Reject stale session requests."""
        s = self.action()
        s2 = self.action('apply', s, 1)
        with self.assertRaises(ValueError):
            self.action('apply', s, 1)
        self.change(SOURCE + '\n# updated')
        with self.assertRaises(ValueError):
            self.action('apply', s2, 1)
        self.assertEqual(len(self.action()['context']), 1)

    def test_close(self):
        """Close an editor proof session."""
        self.action()
        self.server.handle('textDocument/didClose', dict(textDocument=self.doc))
        self.assertFalse(self.server.workbench.sessions)

    def test_unknown_clears(self):
        """Clear obsolete results for unresolved goals."""
        self.change(
            'ontology: Review\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Circle\n',
        )
        warnings = self.notes[-1]['params']['diagnostics']
        self.assertTrue(
            any(
                d.get('code') == 'proof-unknown' and d['severity'] == 2
                for d in warnings
            ),
        )
        self.change(SOURCE)
        self.assertFalse(
            [
                d
                for d in self.notes[-1]['params']['diagnostics']
                if d.get('code', '').startswith('proof-')
            ],
        )

    def test_overlay_analogy(self):
        """Use buffer overlays in analogy requests."""
        for name in ('ecology.model', 'education.model'):
            (self.root / name).write_text((D / 'analogy' / name).read_text())
        self.open('education.model', (D / 'analogy/incomplete.model').read_text())
        self.change((D / 'analogy/transfer.model').read_text())
        html = self.server.handle('model/graph', dict(textDocument=self.doc))
        self.assertIn('"status": "BLOCKED"', html)
        self.assertTrue(
            any(
                d.get('code') == 'proof-blocked'
                for event in self.notes
                for d in event['params']['diagnostics']
            ),
        )

    def test_cannot_export_early(self):
        """Prevent export before the proof is complete."""
        with self.assertRaises(ValueError):
            self.action('export', self.action())


# !SECTION
