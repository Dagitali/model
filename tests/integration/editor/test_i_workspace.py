"""
:mod:`tests.integration.editor.test_i_workspace` module.

Exercise editor workspace requests on open buffers.
"""

import json
import shutil
from typing import Self

import pytest

from modellang_core.language.module_syntax import SECTION_LEVELS
from modellang_core.ontology import STD
from tests import EXAMPLES, ROOT
from tests.support.cli import cli_output
from tests.support.editor import (
    ATTRIBUTES,
    IMPORT,
    LIBRARY,
    LINES,
    SOURCE,
    SQUARE,
    SQUARE_LINE,
    EditorSuite,
)

# SECTION: TESTS


class TestWorkspace(EditorSuite):
    """Check workspace behavior through language server requests."""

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
        locations = [info['location'] for info in finding['relatedInformation']]
        assert self.request('definition', row, 18) == locations
        assert {loc['uri'] for loc in locations} == {
            (self.root / f'{name}.model').as_uri()
            for name in ('biology', 'spreadsheet')
        }
        start = finding['range']['start']
        assert start == {'line': row, 'character': 16}
        choices = {
            item['label']: item['textEdit']
            for item in self.request('completion', row, 18)
            if item['label'].endswith('.Cell')
        }
        assert set(choices) == {'Biology.Cell', 'Spreadsheet.Cell'}
        actions = self.request(
            'codeAction',
            range=finding['range'],
            context=dict(diagnostics=[finding]),
        )
        assert [a['edit']['documentChanges'][0]['edits'][0] for a in actions] == [
            choices['Biology.Cell'],
            choices['Spreadsheet.Cell'],
        ]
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

    def test_dictionary_spellings(self: Self) -> None:
        """Complete labels and predicates against a local vocabulary."""
        source = (EXAMPLES / 'language/mice.model').read_text(encoding='utf8')
        path = self.root / 'lib.model'
        self.open(source, path)
        self.change(IMPORT + '\ninstances:\n  Tom: house_mou')
        options = self.request('completion', 5, 16)
        assert 'g.Mouse' in {item['label'] for item in options}
        self.change(IMPORT + '\ntheorems:\n  hunt: Cha')
        choices = {item['label']: item for item in self.request('completion', 5, 11)}
        assert 'Chases: [Cat, Mouse]' in choices['g.Chases']['documentation']
        self.change(IMPORT + '\ninstances:\n  Tom: g.ratón')
        location = self.request('definition', 5, 12)
        assert location['uri'] == path.as_uri()
        assert location['range']['start']['line'] == source.splitlines().index(
            '  - Mouse',
        )
        self.change(IMPORT + '\ninstances:\n  Tom: g.Mouse # mice')
        assert self.request('definition', 5, 19) is None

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

    def test_locked_dictionary(self: Self) -> None:
        """Resolve inflections offline and reject a changed cache entry."""
        projects = shutil.copytree(
            ROOT / 'projects',
            self.root / 'projects',
            ignore=shutil.ignore_patterns('.model', 'dist'),
        )
        project = projects / 'jerry'
        cli_output('sync', project, '--offline', '--frozen')
        (projects / 'rodents').rename(projects / 'unavailable')
        lock = json.loads((project / 'model.lock').read_bytes())
        record = lock['packages']['rodents']
        cached = project / '.model/packages' / record['sha256'] / 'src/main.model'
        path = project / 'src/main.model'
        text = path.read_text(encoding='utf8')
        self.doc = self.open(text, path)
        row = text.splitlines().index('  Jerry: r.Mouse')
        expected = self.request('definition', row, 13)
        assert expected['uri'] == cached.as_uri()
        assert expected['range']['start'] == {'line': 3, 'character': 4}
        hover = self.request('hover', row, 13)['contents']['value']
        assert 'field-club 1.0.0' in hover and 'Field Club glossary' in hover
        self.open('ontology: Fake\nversion: 1\nclasses:\n  - Fake', cached)
        for term in ('mice', 'ratones', 'r.mice'):
            self.change(text.replace('r.Mouse', term, 1))
            pos = 9 + len(term)
            assert self.request('definition', row, pos) == expected
            choice = 'Mouse' if term.startswith('r.') else 'r.Mouse'
            items = {i['label']: i for i in self.request('completion', row, pos - 1)}
            assert items[choice]['textEdit'] == {
                'range': {
                    'start': {
                        'line': row,
                        'character': 11 if term.startswith('r.') else 9,
                    },
                    'end': {'line': row, 'character': pos},
                },
                'newText': choice,
            }
            assert 'field-club 1.0.0' in items[choice]['detail']
            assert self.diagnostics[0]['relatedInformation'][0]['location'] == expected
        self.change(text)
        assert self.request('prepareRename', row, 13) is None
        cached.write_text(
            '# changed\n' + cached.read_text(encoding='utf8'),
            encoding='utf8',
        )
        self.change(text)
        assert self.diagnostics
        assert self.request('definition', row, 13) is None
        assert not self.request('completion', row, 13)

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


# !SECTION
