"""
:mod:`tests.unit.test_u_module_loading` module.

Check diagnostic ownership during recursive import traversal.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import module_loading, modules
from modellang_core.diagnostics import SourceError, error
from tests import EXAMPLES
from tests.support.headers import compatibility_header

# SECTION: TESTS


class TestModuleLoading:
    """Preserve the original source through nested imports."""

    def test_cached_version(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Check each importer's version even for a cached dependency.

        Parameters
        ----------
        tmp_path : Path
            Temporary project with a shared dependency.
        """
        root = tmp_path.resolve()
        shared = root / 'shared.model'
        shared.write_text('ontology: Shared\nversion: 1\n', encoding='utf8')
        older = root / 'older.model'
        older.write_text(
            f'ontology: Older\n{compatibility_header(18)}\n'
            'imports:\n  lib: shared.model\n',
            encoding='utf8',
        )
        source = (
            'ontology: Entry\nversion: 1\nimports:\n'
            '  first: shared.model\n  second: older.model\n'
        )
        with pytest.raises(SourceError, match='line 4: cannot import a newer') as exc:
            module_loading.load(source, root / 'entry.model')
        assert exc.value.path == older

    def test_duplicate_namespace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Identify the implicit namespace and the conflicting explicit one.

        Parameters
        ----------
        tmp_path : Path
            Temporary dictionary workspace.
        """
        first = tmp_path.resolve() / 'first.model'
        second = tmp_path.resolve() / 'second.model'
        first.write_text('ontology: Shared\nversion: 1\n', encoding='utf8')
        second.write_text(
            'ontology: Other\nversion: 1\nnamespace: Shared\n',
            encoding='utf8',
        )
        source = 'ontology: Entry\nversion: 1\nimports:\n  a: first.model\n  b: second.model\n'
        with pytest.raises(
            SourceError,
            match='line 3: duplicate namespace Shared',
        ) as failure:
            module_loading.load(source, first.parent / 'entry.model')
        assert failure.value.path == second
        assert f'{first}:1' in str(failure.value)

    @pytest.mark.parametrize(
        ('body', 'line', 'column', 'message'),
        [
            ('facts:\n  - ???', 4, 5, 'invalid atom'),
            (
                'vocabulary:\n  Missing:\n    en: bad',
                4,
                3,
                'undeclared vocabulary symbol',
            ),
            (
                'classes:\n  - A\nvocabulary:\n  A:\n    en: ball | Ball',
                7,
                5,
                'duplicate synonym',
            ),
            ('imports:\n  lib: missing.model', 4, 8, 'missing module'),
            (
                'imports:\n  back: entry.model',
                4,
                3,
                'import cycle: entry.model -> lib.model -> entry.model',
            ),
            (
                'classes:\n  - A\nattributes:\n  size:\n    domain: A\n    range: Natural\n    cardinality: 2..1',
                6,
                3,
                'reversed cardinality',
            ),
        ],
    )
    def test_import_location(
        self: Self,
        tmp_path: Path,
        body: str,
        line: int,
        column: int,
        message: str,
    ) -> None:
        """
        Report an imported failure at the dependency's original token.

        Parameters
        ----------
        tmp_path : Path
            Temporary project.
        body : str
            Invalid section in the dependency.
        line, column : int
            Expected one-based location.
        message : str
            Diagnostic fragment identifying the failed check.
        """
        assert modules.load is module_loading.load
        assert modules.BUFFERS is module_loading.BUFFERS
        entry = tmp_path / 'entry.model'
        dependency = tmp_path / 'lib.model'
        text = f'ontology: Lib\nversion: 1\n{body}\n'
        dependency.write_text(text, encoding='utf8')
        source = 'ontology: Entry\nversion: 1\nimports:\n  lib: lib.model\n'
        with pytest.raises(SourceError, match=message) as failure:
            module_loading.load(source, entry.resolve())
        assert failure.value.source == text
        diagnostic = error(failure.value, source, entry)
        assert diagnostic.path == str(dependency.resolve())
        assert (diagnostic.line, diagnostic.column) == (line, column)

    def test_shared_import(self: Self) -> None:
        """Read a shared dependency once per load across different aliases."""
        entry = (EXAMPLES / 'modules/gallery.model').resolve()
        source = entry.read_text(encoding='utf8')
        geometry = entry.parent / 'lib/geometry.model'
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            gallery, _ = module_loading.load(source, entry)
            assert gallery.imports['geo'] is gallery.imports['cat'].imports['g']
            assert sum(call.args[0] == geometry for call in read.call_args_list) == 1


# !SECTION
