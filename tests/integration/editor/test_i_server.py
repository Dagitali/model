"""
:mod:`tests.integration.editor.test_i_server` module.

Exercise editor server requests on open buffers.
"""

import io
import subprocess
import sys
from typing import Self
from unittest.mock import patch

from modellang_core.editor.server import receive
from tests.support.editor import (
    ATTRIBUTES,
    LINES,
    SOURCE,
    SQUARE_LINE,
    EditorSuite,
    frame,
)

# SECTION: TESTS


class TestServer(EditorSuite):
    """Check server behavior through language server requests."""

    filename = 'proof 🚀.model'
    source = SOURCE

    def test_diagnostic_recovery(self: Self) -> None:
        """Clear the analysis error on the next successful revision."""
        with patch(
            'modellang_core.editor.document.Doc.diagnostics',
            side_effect=RuntimeError('analysis failed'),
        ):
            self.change(SOURCE)
        (error,) = self.diagnostics
        assert (error['severity'], error['message']) == (1, 'analysis failed')
        self.change(SOURCE)
        assert self.diagnostics == []

    def test_format(self: Self) -> None:
        """Format source without moving comments."""
        self.change('ontology:Demo   # ok  \r\nversion:  1\r\n')
        assert [x['newText'] for x in self.request('formatting')] == [
            'ontology: Demo   # ok',
            'version: 1',
        ]

    def test_format_guard(self: Self) -> None:
        """Suppress format edits when the checked program would change."""
        self.change('ontology:Demo   # ok  \r\nversion:  1\r\n')
        with patch('modellang_core.language.repairs.dump_ir', side_effect=['a', 'b']):
            assert self.request('formatting') == []

    def test_hover(self: Self) -> None:
        """Distinguish keyword help from an attribute declaration."""
        assert 'Membership' in self.request('hover', SQUARE_LINE, 13)['contents']
        self.change(SOURCE + ATTRIBUTES)
        hover = self.request('hover', len(LINES) + 1, 4)
        detail = hover['contents']['value'].splitlines()[1:]
        assert detail == ['sides:', 'domain: Square', 'range: Natural']

    def test_stdio(self: Self) -> None:
        """Check language server message framing."""
        doc = {'uri': self.doc['uri']}
        frames = [
            frame(id=0, method='initialize'),
            frame(
                method='textDocument/didOpen',
                params=dict(textDocument=dict(self.doc, text=SOURCE)),
            ),
            frame(id=2, method='textDocument/codeLens', params=dict(textDocument=doc)),
            frame(id=3, method='shutdown'),
            frame(method='exit'),
        ]
        proc = subprocess.run(
            [sys.executable, '-m', 'modellang_core.editor.server'],
            input=b''.join(frames),
            capture_output=True,
            timeout=30,
            check=True,
        )
        stream = io.BytesIO(proc.stdout)
        init, report, lenses, shutdown = (receive(stream) for _ in frames[:-1])
        assert isinstance(init, dict) and init['id'] == 0
        assert 'capabilities' in init['result']
        assert isinstance(report, dict) and report['params']['diagnostics'] == []
        assert isinstance(lenses, dict) and lenses['id'] == 2
        assert 'PROVED' in lenses['result'][0]['command']['title']
        assert shutdown == dict(jsonrpc='2.0', id=3, result=None)
        assert not stream.read()
        assert not proc.stderr


# !SECTION
