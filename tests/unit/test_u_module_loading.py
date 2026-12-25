"""
:mod:`tests.unit.test_u_module_loading` module.

Check diagnostic ownership during recursive import traversal.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core import module_loading, modules
from modellang_core.diagnostics import SourceError, error

# SECTION: TESTS


class TestModuleLoading:
    """Preserve the original source through nested imports."""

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


# !SECTION
