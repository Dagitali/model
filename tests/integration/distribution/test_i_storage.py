"""
:mod:`tests.integration.distribution.test_i_storage` module.

Check lock recovery, snapshot integrity, and archive validation.
"""

import json
import shutil
import zipfile
from typing import Self

import pytest

from tests import ROOT
from tests.support.cli import cli_error, cli_output
from tests.support.package_workspace import PackageWorkspace

# SECTION: TESTS


class TestStorage(PackageWorkspace):
    """Check frozen recovery, cache integrity, and archive safety."""

    def test_frozen_recovery(self: Self) -> None:
        """Recover dependencies from a frozen lock."""
        cli_output('lock', self.app)
        old = self.lock.read_bytes()
        shutil.rmtree(self.app / '.model')
        assert 'run model sync' in cli_error('tree', self.app)
        cli_output('sync', self.app, '--offline', '--frozen')
        assert old == self.lock.read_bytes()
        shutil.rmtree(self.app / '.model')
        (self.base / 'src/main.model').write_text('ontology: Other\nversion: 1')
        assert 'integrity' in cli_error('sync', self.app, '--frozen')
        assert old == self.lock.read_bytes()

    @pytest.mark.parametrize('digest', ['', 'a' * 63, 'g' * 64])
    def test_invalid_digest(
        self: Self,
        digest: str,
    ) -> None:
        """
        Reject malformed archive checksums before installing any files.

        Parameters
        ----------
        digest : str
            Explicit but invalid SHA-256 argument.
        """
        (archive,) = (ROOT / 'projects/artifacts').glob('lesson-*.modelpkg')
        target = self.root / 'installed'
        error = cli_error('install', archive, '--target', target, '--sha256', digest)
        assert '64 hexadecimal digits' in error
        assert not target.exists()

    def test_modified_cache(self: Self) -> None:
        """Detect modified cached contents."""
        cli_output('lock', self.app)
        digest = json.loads(self.lock.read_bytes())['packages']['base']['sha256']
        file = self.app / '.model/packages' / digest / 'src/main.model'
        file.write_bytes(file.read_bytes() + b'\n# edited')
        assert 'integrity' in cli_error('build', self.app)
        assert 'integrity' in cli_error('prove', self.main)

    def test_unsafe_entry(self: Self) -> None:
        """Reject unsafe archive paths."""
        archive = self.root / 'bad.modelpkg'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('../bad', 'no')
        cli_error('install', archive, '--target', self.root / 'target')
        assert not (self.root / 'bad').exists()


# !SECTION
