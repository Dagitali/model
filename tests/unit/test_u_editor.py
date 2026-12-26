"""
:mod:`tests.unit.test_u_editor` module.

Test editor cursor offsets, local file URIs, and workspace limits.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import editor
from tests.support.workspace import ModuleSuite

# SECTION: TESTS


class TestEditorOffsets:
    """Exercise editor offsets."""

    def test_surrogate_pair(self: Self) -> None:
        """Keep UTF-16 positions inside a surrogate pair on its left edge."""
        offset: Callable[[str, int], int] = editor.offset
        assert [offset('a🚀b', i) for i in range(5)] == [0, 1, 1, 2, 3]


class TestWorkspace(ModuleSuite):
    """Exercise editor file discovery without creating a large project."""

    def test_file_limit(self: Self) -> None:
        """Count the active document and ignore unrelated workspace roots."""
        create: Callable[[], editor.Workspace] = editor.Workspace
        workspace = create()
        workspace.roots = [self.root / 'other', self.root]
        files: Callable[[Path], list[Path]] = workspace.files
        names = [f'{i}.model' for i in range(499)] + ['notes.txt']
        with patch(
            'modellang_core.editor.os.walk',
            return_value=[(self.root, [], names)],
        ) as walk:
            assert len(files(self.path)) == 500
            walk.assert_called_once_with(self.root)
            names.append('extra.model')
            with pytest.raises(ValueError, match='500 MODEL files maximum'):
                files(self.path)

    def test_local_uris(self: Self) -> None:
        """Accept local files and reject remote hosts and other schemes."""
        path_of: Callable[[str], Path] = editor.path_of
        assert path_of(self.path.as_uri()) == self.path.resolve()
        for uri in ('file://remote/project.model', 'https://example.org/a.model'):
            with pytest.raises(ValueError, match='expected local file URI'):
                path_of(uri)


# !SECTION
