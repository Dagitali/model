"""
:mod:`tests.unit.editor.test_u_workspace` module.

Check editor workspace behavior.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.editor.positions import path_of
from modellang_core.editor.workspace import Workspace
from tests.support.workspace import ModuleSuite

# SECTION: TESTS


class TestWorkspace(ModuleSuite):
    """Exercise editor file discovery without creating a large project."""

    def test_file_limit(self: Self) -> None:
        """Count the active document and ignore unrelated workspace roots."""
        create: Callable[[], Workspace] = Workspace
        workspace = create()
        workspace.roots = [self.root / 'other', self.root]
        files: Callable[[Path], list[Path]] = workspace.files
        names = [f'{i}.model' for i in range(499)] + ['notes.txt']
        with patch(
            'modellang_core.editor.workspace.os.walk',
            return_value=[(self.root, [], names)],
        ) as walk:
            assert len(files(self.path)) == 500
            walk.assert_called_once_with(self.root)
            names.append('extra.model')
            with pytest.raises(ValueError, match='500 MODEL files maximum'):
                files(self.path)

    def test_local_uris(self: Self) -> None:
        """Accept local files and reject remote hosts and other schemes."""
        assert path_of(self.path.as_uri()) == self.path.resolve()
        for uri in ('file://remote/project.model', 'https://example.org/a.model'):
            with pytest.raises(ValueError, match='expected local file URI'):
                path_of(uri)


# !SECTION
