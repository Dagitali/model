"""
:mod:`tests.support.package_workspace` module.

Share isolated lesson projects across package management tests.
"""

import shutil
from pathlib import Path
from typing import Self

import pytest

from tests import ROOT

# SECTION: CONSTANTS


MANIFEST = 'lesson/model.toml'


# !SECTION


# SECTION: CLASSES


class PackageWorkspace:
    """Copy the lesson and its local dependencies without generated files."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Create an isolated package workspace.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.root = shutil.copytree(
            ROOT / 'projects',
            tmp_path / 'projects',
            ignore=shutil.ignore_patterns('model.lock', '.model', 'dist', 'artifacts'),
        )
        self.app = self.root / 'lesson'
        self.base = self.root / 'base'
        self.geo = self.root / 'geometry'
        self.lock = self.app / 'model.lock'
        self.manifest = self.root / MANIFEST
        self.main = self.app / 'src/main.model'


# !SECTION
