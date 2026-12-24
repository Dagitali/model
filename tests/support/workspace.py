"""
:mod:`tests.support.workspace` module.

Isolate suites that create and modify related files.
"""

from pathlib import Path
from typing import ClassVar, Self

import pytest

# SECTION: CLASSES


class WorkspaceSuite:
    """Give each test and its helpers a common working directory."""

    root: Path

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Keep inputs and generated artifacts separate between tests.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace supplied by pytest.
        """
        self.root = tmp_path


class FileSuite(WorkspaceSuite):
    """Use a suite-specific filename inside each isolated workspace."""

    filename: ClassVar[str]

    @property
    def path(self: Self) -> Path:
        """
        Locate the test file.

        Returns
        -------
        Path
            Workspace path without creating the file.
        """
        return self.root / self.filename


class ModuleSuite(FileSuite):
    """Resolve sibling imports relative to an isolated root module."""

    filename = 'main.model'


# !SECTION
