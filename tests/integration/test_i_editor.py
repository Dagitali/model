"""
:mod:`tests.integration.test_i_editor` module.

Test editor requests and language server framing.

Notes
-----
Exercise navigation, diagnostics and rename operations on open buffers.
"""

import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Self

import pytest

from modellang_core.editor import point
from modellang_core.server import Server, receive
from tests.support.cli import invoke

# SECTION: CONSTANTS


SOURCE = Path('examples/proofs/squares.model').read_text()


SQUARE_LINE = SOURCE.splitlines().index('      - ?x is_a Square')


# !SECTION


# SECTION: TESTS


class TestEditor:
    """Exercise editor requests and language server framing."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Open a temporary workspace with an in-memory language server.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.root = tmp_path.resolve()
        self.path = self.root / 'proof 🚀.model'
        self.notes: list[dict[str, Any]] = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.open(SOURCE)

    def open(
        self: Self,
        text: str,
        path: Path | None = None,
    ) -> None:
        """
        Notify the server that a document has opened.

        Parameters
        ----------
        text : str
            Source text to interpret.
        path : Path, optional
            Location of the source or artifact.
        """
        self.server.handle(
            'textDocument/didOpen',
            dict(
                textDocument=dict(
                    uri=(path or self.path).as_uri(),
                    text=text,
                    version=1,
                ),
            ),
        )

    def request(
        self: Self,
        method: str,
        line: int = 0,
        col: int = 0,
        path: Path | None = None,
        **extras: object,
    ) -> Any:
        """
        Dispatch a document request at the specified position.

        Parameters
        ----------
        method : str
            Operation selected by the caller.
        line : int, optional
            Zero-based cursor line.
        col : int, optional
            Cursor column in the test document.
        path : Path, optional
            Location of the source or artifact.
        **extras : object
            Additional protocol request fields.

        Returns
        -------
        object
            Method-specific result, such as a location, list or null.
        """
        return self.server.handle(
            'textDocument/' + method,
            dict(
                textDocument=dict(uri=(path or self.path).as_uri()),
                position=dict(line=line, character=col),
                **extras,
            ),
        )

    def change(
        self: Self,
        text: str,
        version: int = 2,
    ) -> None:
        """
        Replace the buffer and publish its document version.

        Parameters
        ----------
        text : str
            Source text to interpret.
        version : int, optional
            New document revision number.
        """
        self.server.handle(
            'textDocument/didChange',
            dict(
                textDocument=dict(uri=self.path.as_uri(), version=version),
                contentChanges=[dict(text=text)],
            ),
        )

    def test_navigation(self: Self) -> None:
        """Resolve definitions and references at the cursor."""
        assert self.notes[-1]['params']['diagnostics'] == []
        assert self.request('definition', SQUARE_LINE, 17)['range']['start'][
            'line'
        ] == SOURCE.splitlines().index('  - Square')
        assert 'Square' in self.request('hover', SQUARE_LINE, 17)['contents']['value']
        assert (
            len(
                self.request(
                    'references',
                    SQUARE_LINE,
                    17,
                    context={
                        'includeDeclaration': True,
                    },
                ),
            )
            == 3
        )
        assert (
            len(
                self.request(
                    'references',
                    SQUARE_LINE,
                    17,
                    context={'includeDeclaration': False},
                ),
            )
            == 2
        )
        assert 'Square' in [s['name'] for s in self.request('documentSymbol')]

    def test_diagnostics(self: Self) -> None:
        """Refresh diagnostics after buffer changes."""
        self.change(SOURCE.replace('is_a Square', 'is_a Hexagon'))
        assert self.notes[-1]['params']['diagnostics'][0]['severity'] == 1
        self.change(SOURCE, 1)
        assert 'Hexagon' in self.server.buffers[self.path]
        self.change(SOURCE, 3)
        assert self.notes[-1]['params']['diagnostics'] == []
        self.request('didClose')
        assert not self.server.buffers

    def test_lenses(self: Self) -> None:
        """Display proof outcomes above their declarations."""
        lens = self.request('codeLens')[0]
        assert lens['range']['start']['line'] == SOURCE.splitlines().index(
            '  square_is_quadrilateral:',
        )
        assert lens['command']['command'] == 'model.explore'
        assert 'PROVED' in lens['command']['title']
        proofs = self.server.handle(
            'model/proofs',
            dict(textDocument=dict(uri=self.path.as_uri())),
        )
        assert 'Every square is a rectangle' in proofs[0]['detail']
        self.change(Path('examples/semantics/campus.model').read_text())
        assert [x['command']['title'].split()[0] for x in self.request('codeLens')] == [
            'PROVED',
            'UNKNOWN',
        ]

    def test_strategies(self: Self) -> None:
        """Expose proof strategies in the editor."""
        self.change(Path('examples/proofs/strategies.model').read_text())
        assert len(self.request('codeLens')) == 7
        rows = self.server.handle(
            'model/proofs',
            dict(textDocument=dict(uri=self.path.as_uri())),
        )
        assert 'Base case' in rows[1]['detail']

    def test_completion(self: Self) -> None:
        """Check context-sensitive completions."""
        names = {c['label'] for c in self.request('completion', SQUARE_LINE, 18)}
        assert 'Square' in names
        assert 'square_is_rectangle' not in names
        line = '  demo: 🚀 \\for'
        self.change('theorems:\n' + line)
        option = self.request('completion', 1, point(1, line)['character'])[0]
        assert option['textEdit']['newText'] == '∀'
        assert option['textEdit']['range']['start']['character'] == 11

    def test_format(self: Self) -> None:
        """Format source without moving comments."""
        self.change('ontology:Demo   # ok  \r\nversion:  1\r\n')
        assert [x['newText'] for x in self.request('formatting')] == [
            'ontology: Demo   # ok',
            'version: 1',
        ]

    def test_rename(self: Self) -> None:
        """Restrict rename edits to relevant identifiers."""
        self.change(SOURCE + '# Square\nvocabulary:\n  Square:\n    en: Square\n')
        result = self.request('rename', SQUARE_LINE, 17, newName='Tile')['changes']
        assert len(result[self.path.as_uri()]) == 4
        assert self.request('prepareRename', SQUARE_LINE, 17) is not None
        for x in ('Rectangle', 'Bad name', 'is_a'):
            with pytest.raises(ValueError):
                self.request('rename', SQUARE_LINE, 17, newName=x)

    def test_import_buffers(self: Self) -> None:
        """Resolve imports against unsaved buffers."""
        dep = self.root / 'lib.model'
        dep.write_text('ontology: Geo\nversion: 1\nclasses:\n  - Box')
        src = 'ontology: App\nversion: 1\nimports:\n  g: lib.model\ninstances:\n  S: g.Tile'
        self.change(src)
        assert self.notes[-1]['params']['diagnostics']
        self.open(dep.read_text().replace('Box', 'Tile'), dep)
        assert not self.notes[-2]['params']['diagnostics']
        assert self.request('definition', 5, 9)['uri'] == dep.as_uri()
        assert 'Tile' in [c['label'] for c in self.request('completion', 5, 7)]
        edits = self.request('rename', 5, 9, newName='Square')['changes']
        assert set(edits) == {self.path.as_uri(), dep.as_uri()}
        assert 'Box' in dep.read_text()

    def test_std(self: Self) -> None:
        """Protect standard library definitions."""
        self.change(
            'ontology: App\nversion: 1\nimports:\n  g: std.geometry\ninstances:\n  S: g.Square',
        )
        assert self.request('definition', 5, 8)['uri'].endswith(
            '/stdlib/geometry.model',
        )
        assert self.request('prepareRename', 5, 8) is None
        with pytest.raises(ValueError):
            self.request('rename', 5, 8, newName='Box')

    def test_package(self: Self) -> None:
        """Navigate installed package imports."""
        shutil.copytree(
            'projects',
            self.root / 'projects',
            ignore=shutil.ignore_patterns('.model', 'dist'),
        )
        project = self.root / 'projects/lesson'
        code, _, err = invoke('sync', str(project), '--offline', '--frozen')
        assert code == 0, err
        file = project / 'src/main.model'
        source = file.read_text(encoding='utf8')
        self.open(source, file)
        lines = source.splitlines()
        instance = lines.index('  S: g.Square')
        dependency = lines.index('  g: pkg.geometry')
        definition = self.request(
            'definition',
            instance,
            lines[instance].index('Square'),
            path=file,
        )
        assert definition is not None
        assert '/.model/packages/' in definition['uri']
        completions = self.request(
            'completion',
            dependency,
            lines[dependency].index('geometry'),
            path=file,
        )
        assert 'geometry' in [item['label'] for item in completions]

    def test_stdio(self: Self) -> None:
        """Check language server message framing."""
        messages = [
            ('initialize', {}),
            (
                'textDocument/didOpen',
                dict(textDocument=dict(uri=self.path.as_uri(), version=1, text=SOURCE)),
            ),
            ('textDocument/codeLens', dict(textDocument=dict(uri=self.path.as_uri()))),
            ('shutdown', {}),
            ('exit', {}),
        ]
        frames = []
        for i, (method, params) in enumerate(messages):
            msg = dict(jsonrpc='2.0', method=method, params=params)
            if i in (0, 2, 3):
                msg['id'] = i
            data = json.dumps(msg, ensure_ascii=False).encode()
            frames.append(f'Content-Length: {len(data)}\r\n\r\n'.encode() + data)
        proc = subprocess.run(
            [sys.executable, '-m', 'modellang_core.server'],
            input=b''.join(frames),
            capture_output=True,
            timeout=30,
            check=True,
        )
        stream = io.BytesIO(proc.stdout)
        assert 'capabilities' in receive(stream)['result']
        assert receive(stream)['params']['diagnostics'] == []
        assert 'PROVED' in receive(stream)['result'][0]['command']['title']
        assert receive(stream)['result'] is None
        assert not stream.read()


# !SECTION
