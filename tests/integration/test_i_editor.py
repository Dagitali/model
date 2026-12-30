"""
:mod:`tests.integration.test_i_editor` module.

Test editor requests and language server framing.

Notes
-----
Exercise navigation, diagnostics, and rename operations on open buffers.
"""

import io
import shutil
import subprocess
import sys
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.module_syntax import SECTION_LEVELS
from modellang_core.server import receive
from modellang_core.standard_library import STD
from tests import EXAMPLES, ROOT
from tests.support.cli import cli_output
from tests.support.editor import EditorSuite, frame

# SECTION: CONSTANTS


SOURCE = (EXAMPLES / 'proofs/squares.model').read_text(encoding='utf-8')
ATTRIBUTES = 'attributes:\n  sides:\n    domain: Square\n    range: Natural\n'
LINES = SOURCE.splitlines()
SQUARE_LINE = LINES.index('      - ?x is_a Square')
SQUARE = (SQUARE_LINE, LINES[SQUARE_LINE].index('Square'))
IMPORT = 'ontology: App\nversion: 1\nimports:\n  g: lib.model'
LIBRARY = 'ontology: Geo\nversion: 1\nclasses:\n  - Box'


# !SECTION


# SECTION: TESTS


class TestEditor(EditorSuite):
    """Exercise editor requests and language server framing."""

    filename = 'proof 🚀.model'
    source = SOURCE

    def test_completion(self: Self) -> None:
        """Check context-sensitive completions."""
        names = {c['label'] for c in self.request('completion', SQUARE_LINE, 18)}
        assert 'Square' in names
        assert 'square_is_rectangle' not in names
        line = '  demo: 🚀 \\for'
        self.change('theorems:\n' + line)
        option = self.request('completion', 1, len(line.encode('utf-16-le')) // 2)[0]
        assert option['textEdit']['newText'] == '∀'
        assert option['textEdit']['range']['start']['character'] == 11

    def test_concept_attributes(self: Self) -> None:
        """Check concept diagnostics, proofs, symbols, and completions."""
        self.change((EXAMPLES / 'concepts/geometry.model').read_text(encoding='utf-8'))
        assert self.diagnostics == []
        assert len(self.request('model/proofs')) == 3
        symbols = self.request('documentSymbol')
        kinds = {item['name']: item['kind'] for item in symbols}
        assert 'where' not in kinds
        assert kinds['sides'] == 7  # Language Server Protocol Property
        items = self.request('completion', 5, 4)
        assert 'disjoint_with' in {item['label'] for item in items}

    def test_diagnostic_recovery(self: Self) -> None:
        """Clear the analysis error on the next successful revision."""
        with patch(
            'modellang_core.editor.Doc.diagnostics',
            side_effect=RuntimeError('analysis failed'),
        ):
            self.change(SOURCE)
        (error,) = self.diagnostics
        assert (error['severity'], error['message']) == (1, 'analysis failed')
        self.change(SOURCE)
        assert self.diagnostics == []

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

    def test_dictionary_choices(self: Self) -> None:
        """Offer both imports and replace only the ambiguous class name."""
        folder = EXAMPLES / 'language/cells'
        for filename in ('biology.model', 'spreadsheet.model'):
            shutil.copyfile(folder / filename, self.root / filename)
        source = (folder / 'workspace.model').read_text(encoding='utf8')
        row = len(source.splitlines()) + 1
        source += 'facts:\n  - Sample is_a Cell'
        self.change(source)
        (finding,) = self.diagnostics
        assert "ambiguous class 'Cell'" in finding['message']
        assert 'Biology.Cell or Spreadsheet.Cell' in finding['message']
        start = finding['range']['start']
        assert start == {'line': row, 'character': 16}
        choices = {
            item['label']: item['textEdit']
            for item in self.request('completion', row, 18)
            if item['label'].endswith('.Cell')
        }
        assert set(choices) == {'Biology.Cell', 'Spreadsheet.Cell'}
        for label, edit in choices.items():
            assert edit == {'range': finding['range'], 'newText': label}
            self.change(source.removesuffix('Cell') + label)
            assert self.diagnostics == []
            target = self.request('definition', row, 16 + len(label))
            assert (
                target['uri']
                == (self.root / (label.split('.')[0].lower() + '.model')).as_uri()
            )

        self.change(source.replace('Neuron: Biology.Cell', 'Neuron: Spreadsheet.Cell'))
        biology = self.root / 'biology.model'
        self.open(
            biology.read_text(encoding='utf8')
            .replace('Cell', 'Tissue')
            .replace('cell', 'tissue'),
            biology,
        )
        (finding,) = self.diagnostics
        assert 'Spreadsheet.Cell' in finding['message']
        assert 'Biology.Cell' not in finding['message']
        assert 'Biology.Cell' not in {
            item['label'] for item in self.request('completion', row, 20)
        }

    def test_format(self: Self) -> None:
        """Format source without moving comments."""
        self.change('ontology:Demo   # ok  \r\nversion:  1\r\n')
        assert [x['newText'] for x in self.request('formatting')] == [
            'ontology: Demo   # ok',
            'version: 1',
        ]

    def test_hover(self: Self) -> None:
        """Distinguish keyword help from an attribute declaration."""
        assert 'Membership' in self.request('hover', SQUARE_LINE, 13)['contents']
        self.change(SOURCE + ATTRIBUTES)
        hover = self.request('hover', len(LINES) + 1, 4)
        detail = hover['contents']['value'].splitlines()[1:]
        assert detail == ['sides:', 'domain: Square', 'range: Natural']

    def test_import_buffers(self: Self) -> None:
        """Resolve imports against unsaved buffers."""
        dep = self.root / 'lib.model'
        dep.write_text(LIBRARY, encoding='utf-8')
        self.change(IMPORT + '\ninstances:\n  S: g.Tile')
        assert self.diagnostics
        self.notes.clear()
        self.open(LIBRARY.replace('Box', 'Tile'), dep)
        assert self.diagnostics == []
        for cursor in ((3, 7), (5, 9)):
            assert self.request('definition', *cursor)['uri'] == dep.as_uri()
        assert 'Tile' in [c['label'] for c in self.request('completion', 5, 7)]
        edits = self.request('rename', 5, 9, newName='Square')['changes']
        assert set(edits) == {self.path.as_uri(), dep.as_uri()}
        assert dep.read_text(encoding='utf-8') == LIBRARY

    def test_import_completion(self: Self) -> None:
        """Offer local and standard imports even without a package lock."""
        src = self.root / 'src'
        (src / 'lib').mkdir(parents=True)
        for name in ('local.model', 'lib/nested.model', 'main.model'):
            (src / name).touch()
        text = IMPORT.replace('lib.model', 'pkg.missing') + '\ninstances:\n  S: g.Box'
        doc = self.open(text, src / 'main.model')
        options = self.request('completion', 3, 5, document=doc)
        labels = {o['label'] for o in options}
        assert {'local.model', 'lib/nested.model', 'std.geometry'} <= labels
        assert 'main.model' not in labels
        assert self.request('completion', 5, 7, document=doc) == []
        alias = self.request('definition', 5, 5, document=doc)
        assert alias['range']['start'] == dict(line=3, character=2)
        assert self.request('definition', 5, 8, document=doc) is None
        assert (
            self.request(
                'references',
                5,
                8,
                document=doc,
                context={'includeDeclaration': True},
            )
            == []
        )
        assert self.request('definition', 2, 0, document=doc) is None
        for target in ('../outside.model', 'unknown', ''):
            self.change(
                IMPORT.replace('lib.model', target) + '\ninstances:\n  S: g.Box',
            )
            assert self.request('definition', 5, 8) is None

    def test_import_diagnostic(self: Self) -> None:
        """Point an imported syntax error at its alias in the parent."""
        dep = self.root / 'lib.model'
        dep.write_text(LIBRARY.replace('  -', '   -'), encoding='utf-8')
        self.change(IMPORT)
        (error,) = self.diagnostics
        assert error['range']['start'] == dict(line=3, character=0)
        assert 'lib.model:4:' in error['message']

    def test_import_table_rename(self: Self) -> None:
        """Keep a library intact when a table references its declaration."""
        dep = self.root / 'lib.model'
        dep.write_text(LIBRARY, encoding='utf-8')
        self.change(IMPORT + '\ninstances{entity,class}:\n  S,g.Box')
        with pytest.raises(ValueError, match='managed or table'):
            self.request('rename', 5, 7, newName='Tile')
        assert dep.read_text(encoding='utf-8') == LIBRARY

    def test_lenses(self: Self) -> None:
        """Display proof outcomes above their declarations."""
        with patch(
            'modellang_core.editor.report',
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
            patch('modellang_core.editor.report'),
            patch(
                'modellang_core.editor.io.StringIO',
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

    def test_package(self: Self) -> None:
        """Navigate installed package imports."""
        shutil.copytree(
            ROOT / 'projects',
            self.root / 'projects',
            ignore=shutil.ignore_patterns('.model', 'dist'),
        )
        project = self.root / 'projects/lesson'
        cli_output('sync', project, '--offline', '--frozen')
        file = project / 'src/main.model'
        source = file.read_text(encoding='utf-8')
        document = self.open(source, file)
        lines = source.splitlines()
        instance = lines.index('  S: g.Square')
        dependency = lines.index('  g: pkg.geometry')
        pos = (instance, lines[instance].index('Square'))
        definition = self.request('definition', *pos, document=document)
        assert definition is not None
        assert '/.model/packages/' in definition['uri']
        pos = (dependency, lines[dependency].index('geometry'))
        completions = self.request('completion', *pos, document=document)
        assert 'geometry' in [item['label'] for item in completions]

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

    def test_rename(self: Self) -> None:
        """Restrict rename edits to relevant identifiers."""
        self.change(SOURCE + '# Square\nvocabulary:\n  Square:\n    en: Square\n')
        label = len(LINES) + 3
        assert self.request('prepareRename', label, 9) is None
        assert self.request('definition', SQUARE_LINE, 9) is None
        assert self.request('hover', SQUARE_LINE, 0) is None
        (self.root / 'other.model').write_text(SOURCE, encoding='utf-8')
        result = self.request('rename', *SQUARE, newName='Tile')['changes']
        assert set(result) == {self.doc['uri']}
        assert len(result[self.doc['uri']]) == 4
        assert self.request('prepareRename', *SQUARE) is not None
        for name in ('Rectangle', 'Bad name', 'is_a'):
            with pytest.raises(ValueError, match='Invalid or conflicting name'):
                self.request('rename', *SQUARE, newName=name)

    def test_section_completion(self: Self) -> None:
        """Offer every extension section known to the module parser."""
        items = self.request('completion', 0, 0)
        names = {item['label'] for item in items}
        assert set.union(*SECTION_LEVELS.values()) <= names

    def test_standard_dictionary(self: Self) -> None:
        """Complete imported classes and navigate implicit individuals."""
        source = IMPORT.replace('lib.model', 'std.si')
        self.change(source + '\ninstances:\n  S: Base')
        options = self.request('completion', 5, 9)
        assert 'g.BaseUnit' in {opt['label'] for opt in options}
        self.change(source + '\nproofs:\n  - g.Meter is_a g.Unit')
        target = self.request('definition', 5, 7)
        path = STD / 'si.model'
        assert target['uri'] == path.as_uri()
        row = target['range']['start']['line']
        assert (
            path.read_text(encoding='utf8')
            .splitlines()[row]
            .strip()
            .startswith('- Meter is_a BaseUnit')
        )
        assert self.request('prepareRename', 5, 7) is None

    def test_std(self: Self) -> None:
        """Protect standard library definitions."""
        self.change(
            IMPORT.replace('lib.model', 'std.geometry') + '\ninstances:\n  S: g.Square',
        )
        uri = self.request('definition', 5, 8)['uri']
        assert uri.endswith('/stdlib/geometry.model')
        assert 'geometry' in {o['label'] for o in self.request('completion', 3, 9)}
        assert self.request('prepareRename', 5, 8) is None
        with pytest.raises(ValueError, match='editable class'):
            self.request('rename', 5, 8, newName='Box')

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
            [sys.executable, '-m', 'modellang_core.server'],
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

    def test_strategies(self: Self) -> None:
        """Expose proof strategies in the editor."""
        self.change((EXAMPLES / 'proofs/strategies.model').read_text(encoding='utf-8'))
        assert len(self.request('codeLens')) == 7
        rows = self.request('model/proofs')
        assert 'Base case' in rows[1]['detail']

    @pytest.mark.parametrize(
        ('suffix', 'included', 'excluded'),
        [
            ('', 'ontology', 'Square'),
            ('imports:\n  geo: std.geometry\nfacts:\n  - ', 'geo', 'automatic'),
            ('strategies:\n  demo: ', 'automatic', 'degree'),
            ('fuzzy:\nproofs:\n  - ', 'degree', 'automatic'),
            ('facts:\n  - S has_a ', 'sides', 'Square'),
            ('proofs:\n  apply: ', 'square_is_rectangle', 'Square'),
        ],
    )
    def test_filtered_completions(
        self: Self,
        suffix: str,
        included: str,
        excluded: str,
    ) -> None:
        """
        Filter suggestions by the declaration or proof step under edit.

        Parameters
        ----------
        suffix : str
            Partial declaration or proof step ending at the cursor.
        included : str
            Expected completion label.
        excluded : str
            Label that belongs to another context.
        """
        text = SOURCE + ATTRIBUTES + suffix
        self.change(text)
        cursor = text.count('\n'), len(text.rpartition('\n')[2])
        labels = {row['label'] for row in self.request('completion', *cursor)}
        assert included in labels
        assert excluded not in labels


# !SECTION
