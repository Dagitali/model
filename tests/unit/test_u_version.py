"""
:mod:`tests.unit.test_u_version` module.

Test version selection for source trees and installed distributions.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import version

# SECTION: TESTS


class TestVersion:
    """Keep release identities independent of the caller's environment."""

    @pytest.mark.parametrize(
        'package, public',
        [
            ('0.1.0', '0.1.0'),
            ('0.1.0rc12', '0.1.0-rc.12'),
            ('0.1.0-rc.12', '0.1.0-rc.12'),
            ('0.1.0.dev1230002', '0.1.0.dev1230002'),
        ],
    )
    def test_installed_version(
        self: Self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        package: str,
        public: str,
    ) -> None:
        """
        Ignore the caller's project when reading installed metadata.

        Parameters
        ----------
        tmp_path : Path
            Temporary installation and unrelated working directory.
        monkeypatch : pytest.MonkeyPatch
            Restore the module path and working directory.
        package : str
            Version from the installed distribution.
        public : str
            Expected CLI and language server spelling.
        """
        monkeypatch.chdir(tmp_path)
        Path('pyproject.toml').write_text('[project]\nversion = "9.9.9"\n')
        location = tmp_path / 'site-packages/modellang_core/version.py'
        monkeypatch.setattr(version, '__file__', str(location))
        with patch.object(
            version,
            'installed_version',
            return_value=package,
        ) as metadata:
            assert version.runtime_version() == public
            metadata.assert_called_once_with('modellang-core')

    @pytest.mark.parametrize('field', ['', 'version = ""', 'version = 1'])
    def test_invalid_project(
        self: Self,
        tmp_path: Path,
        field: str,
    ) -> None:
        """
        Reject missing and invalid project versions.

        Parameters
        ----------
        tmp_path : Path
            Directory for the invalid project metadata.
        field : str
            Version declaration under test.
        """
        (tmp_path / 'pyproject.toml').write_text(
            f'version = "9.9.9"\n[project]\n{field}\n',
        )
        with pytest.raises(ValueError, match='Missing package version'):
            version.project_version(tmp_path)

    def test_source_version(
        self: Self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Prefer source and editable code over stale installation metadata.

        Parameters
        ----------
        tmp_path : Path
            Directory containing a checkout and its project table.
        monkeypatch : pytest.MonkeyPatch
            Restore the original module path.
        """
        location = tmp_path / 'modellang_core/version.py'
        monkeypatch.setattr(version, '__file__', str(location))
        (tmp_path / 'pyproject.toml').write_text(
            '[tool.example]\nversion = "9.9.9"\n[project]\nversion = "0.2.0rc3"\n',
        )
        with patch.object(
            version,
            'installed_version',
            return_value='0.1.0',
        ) as metadata:
            assert version.runtime_version() == '0.2.0-rc.3'
            metadata.assert_not_called()


# !SECTION
