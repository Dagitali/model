"""
:mod:`tests.test_editor` module.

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
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core.editor import point
from modellang_core.server import Server, receive
from tests.test_release import invoke

# SECTION: CONSTANTS


SOURCE = Path('examples/proofs/squares.model').read_text()


SQUARE_LINE = SOURCE.splitlines().index('      - ?x is_a Square')


# !SECTION


# SECTION: TESTS


class EditorTests(TestCase):
    """Exercise editor requests and language server framing."""

    def setUp(self):
        """Open a temporary workspace with an in-memory language server."""
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / 'proof 🚀.model'
        self.notes = []
        self.server = Server(self.notes.append)
        self.server.handle('initialize', {'rootUri': self.root.as_uri()})
        self.open(SOURCE)

    def open(self, text, path=None):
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

    def request(self, method, line=0, col=0, path=None, **extras):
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
        **extras : dict
            Additional protocol request fields.

        Returns
        -------
        object
            Language server response for the requested method.
        """
        return self.server.handle(
            'textDocument/' + method,
            dict(
                textDocument=dict(uri=(path or self.path).as_uri()),
                position=dict(line=line, character=col),
                **extras,
            ),
        )

    def change(self, text, version=2):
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

    def test_navigation(self):
        """Resolve definitions and references at the cursor."""
        self.assertEqual(self.notes[-1]['params']['diagnostics'], [])
        self.assertEqual(
            self.request('definition', SQUARE_LINE, 17)['range']['start']['line'],
            SOURCE.splitlines().index('  - Square'),
        )
        self.assertIn(
            'Square',
            self.request('hover', SQUARE_LINE, 17)['contents']['value'],
        )
        self.assertEqual(
            len(
                self.request(
                    'references',
                    SQUARE_LINE,
                    17,
                    context={
                        'includeDeclaration': True,
                    },
                ),
            ),
            3,
        )
        self.assertEqual(
            len(
                self.request(
                    'references',
                    SQUARE_LINE,
                    17,
                    context={'includeDeclaration': False},
                ),
            ),
            2,
        )
        self.assertIn('Square', [s['name'] for s in self.request('documentSymbol')])

    def test_diagnostics(self):
        """Refresh diagnostics after buffer changes."""
        self.change(SOURCE.replace('is_a Square', 'is_a Hexagon'))
        self.assertEqual(self.notes[-1]['params']['diagnostics'][0]['severity'], 1)
        self.change(SOURCE, 1)
        self.assertIn('Hexagon', self.server.buffers[self.path])
        self.change(SOURCE, 3)
        self.assertEqual(self.notes[-1]['params']['diagnostics'], [])
        self.request('didClose')
        self.assertFalse(self.server.buffers)

    def test_lenses(self):
        """Display proof outcomes above their declarations."""
        lens = self.request('codeLens')[0]
        self.assertEqual(
            lens['range']['start']['line'],
            SOURCE.splitlines().index('  square_is_quadrilateral:'),
        )
        self.assertEqual(lens['command']['command'], 'model.explore')
        self.assertIn('PROVED', lens['command']['title'])
        proofs = self.server.handle(
            'model/proofs',
            dict(textDocument=dict(uri=self.path.as_uri())),
        )
        self.assertIn('Every square is a rectangle', proofs[0]['detail'])
        self.change(Path('examples/semantics/campus.model').read_text())
        self.assertEqual(
            [x['command']['title'].split()[0] for x in self.request('codeLens')],
            ['PROVED', 'UNKNOWN'],
        )

    def test_strategies(self):
        """Expose proof strategies in the editor."""
        self.change(Path('examples/proofs/strategies.model').read_text())
        self.assertEqual(len(self.request('codeLens')), 7)
        rows = self.server.handle(
            'model/proofs',
            dict(textDocument=dict(uri=self.path.as_uri())),
        )
        self.assertIn('Base case', rows[1]['detail'])

    def test_completion(self):
        """Check context-sensitive completions."""
        names = {c['label'] for c in self.request('completion', SQUARE_LINE, 18)}
        self.assertIn('Square', names)
        self.assertNotIn('square_is_rectangle', names)
        line = '  demo: 🚀 \\for'
        self.change('theorems:\n' + line)
        option = self.request('completion', 1, point(1, line)['character'])[0]
        self.assertEqual(option['textEdit']['newText'], '∀')
        self.assertEqual(option['textEdit']['range']['start']['character'], 11)

    def test_format(self):
        """Format source without moving comments."""
        self.change('ontology:Demo   # ok  \r\nversion:  1\r\n')
        self.assertEqual(
            [x['newText'] for x in self.request('formatting')],
            ['ontology: Demo   # ok', 'version: 1'],
        )

    def test_rename(self):
        """Restrict rename edits to relevant identifiers."""
        self.change(SOURCE + '# Square\nvocabulary:\n  Square:\n    en: Square\n')
        result = self.request('rename', SQUARE_LINE, 17, newName='Tile')['changes']
        self.assertEqual(len(result[self.path.as_uri()]), 4)
        self.assertIsNotNone(self.request('prepareRename', SQUARE_LINE, 17))
        for x in ('Rectangle', 'Bad name', 'is_a'):
            with self.assertRaises(ValueError):
                self.request('rename', SQUARE_LINE, 17, newName=x)

    def test_import_buffers(self):
        """Resolve imports against unsaved buffers."""
        dep = self.root / 'lib.model'
        dep.write_text('ontology: Geo\nversion: 1\nclasses:\n  - Box')
        src = 'ontology: App\nversion: 1\nimports:\n  g: lib.model\ninstances:\n  S: g.Tile'
        self.change(src)
        self.assertTrue(self.notes[-1]['params']['diagnostics'])
        self.open(dep.read_text().replace('Box', 'Tile'), dep)
        self.assertFalse(self.notes[-2]['params']['diagnostics'])
        self.assertEqual(self.request('definition', 5, 9)['uri'], dep.as_uri())
        self.assertIn('Tile', [c['label'] for c in self.request('completion', 5, 7)])
        edits = self.request('rename', 5, 9, newName='Square')['changes']
        self.assertEqual(set(edits), {self.path.as_uri(), dep.as_uri()})
        self.assertIn('Box', dep.read_text())

    def test_std(self):
        """Protect standard library definitions."""
        self.change(
            'ontology: App\nversion: 1\nimports:\n  g: std.geometry\ninstances:\n  S: g.Square',
        )
        self.assertTrue(
            self.request('definition', 5, 8)['uri'].endswith('/stdlib/geometry.model'),
        )
        self.assertIsNone(self.request('prepareRename', 5, 8))
        with self.assertRaises(ValueError):
            self.request('rename', 5, 8, newName='Box')

    def test_package(self):
        """Navigate installed package imports."""
        shutil.copytree(
            'projects',
            self.root / 'projects',
            ignore=shutil.ignore_patterns('.model', 'dist'),
        )
        project = self.root / 'projects/lesson'
        code, _, err = invoke('sync', str(project), '--offline', '--frozen')
        self.assertEqual(code, 0, err)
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
        self.assertIsNotNone(definition)
        self.assertIn('/.model/packages/', definition['uri'])
        completions = self.request(
            'completion',
            dependency,
            lines[dependency].index('geometry'),
            path=file,
        )
        self.assertIn('geometry', [item['label'] for item in completions])

    def test_stdio(self):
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
        self.assertIn('capabilities', receive(stream)['result'])
        self.assertEqual(receive(stream)['params']['diagnostics'], [])
        self.assertIn('PROVED', receive(stream)['result'][0]['command']['title'])
        self.assertIsNone(receive(stream)['result'])
        self.assertFalse(stream.read())


# !SECTION
