"""
:mod:`tests.integration.test_i_packages` module.

Test offline package resolution and installation.

Notes
-----
Exercise frozen installs, dependency conflicts and cyclic imports.
"""

import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Self

import pytest

from modellang_core.resolver import matches
from tests.support.cli import invoke

# SECTION: TESTS


class TestPackages:
    """Exercise offline package resolution and installation."""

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
        self.root = tmp_path
        shutil.copytree(
            'projects',
            self.root,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns('model.lock', '.model', 'dist'),
        )
        self.app = self.root / 'lesson'
        self.base = self.root / 'base'
        self.geo = self.root / 'geometry'
        self.lock = self.app / 'model.lock'

    def ok(
        self: Self,
        *args: str | Path,
    ) -> str:
        """
        Require a successful package command and collect its output.

        Parameters
        ----------
        *args : str or Path
            Operands in the order supplied by the caller.

        Returns
        -------
        str
            Standard output of the successful command.
        """
        code, out, err = invoke(*map(str, args))
        assert code == 0, err
        return out

    def bad(
        self: Self,
        *args: str | Path,
    ) -> str:
        """
        Require a failed package command and collect its diagnostic.

        Parameters
        ----------
        *args : str or Path
            Operands in the order supplied by the caller.

        Returns
        -------
        str
            Diagnostic from the rejected command.
        """
        code, out, err = invoke(*map(str, args))
        assert code == 2, out + err
        return err

    def test_init(self: Self) -> None:
        """Initialize a package workspace."""
        folder = self.root / 'new-project'
        self.ok('init', folder)
        self.bad('init', folder)
        self.bad('sync', folder, '--frozen')
        self.ok('sync', folder)
        self.ok('test', folder)

    def test_versions(self: Self) -> None:
        """Check package version constraints."""
        for v, s, ok in [
            ('1.10.0', '^1.9.0', True),
            ('0.3.0', '^0.2.1', False),
            ('0.0.5', '^0.0.4', False),
            ('1.4.0', '~1.3.0', False),
            ('1.3.7', '>=1.3.0, <2.0.0', True),
            ('2.0.0', '*', True),
            ('1.0.1', '1.0.0', False),
        ]:
            assert matches(v, s) == ok
        for s in ['^1', '1.0.0-beta', '>=01.0.0', '1.2.x', '']:
            with pytest.raises(ValueError):
                matches('1.0.0', s)

    def test_diamond(self: Self) -> None:
        """Resolve a diamond dependency graph."""
        self.ok('lock', self.app)
        assert len(json.loads(self.lock.read_text())['packages']) == 3
        assert 'PROVED' in self.ok('prove', self.app / 'src/main.model')
        assert 'PROVED' in self.ok('test', self.app)
        self.ok('docs', self.app)
        assert 'Foundation.Polygon' in (self.app / 'dist/ontology.md').read_text()
        assert 'base 1.2.0' in self.ok('tree', self.app)

    def test_frozen_recovery(self: Self) -> None:
        """Recover dependencies from a frozen lock."""
        self.ok('lock', self.app)
        old = self.lock.read_bytes()
        shutil.rmtree(self.app / '.model')
        self.ok('sync', self.app, '--offline', '--frozen')
        assert old == self.lock.read_bytes()
        shutil.rmtree(self.app / '.model')
        (self.base / 'src/main.model').write_text('ontology: Other\nversion: 1')
        assert 'integrity' in self.bad('sync', self.app, '--frozen')
        assert old == self.lock.read_bytes()

    def test_conflict(self: Self) -> None:
        """Report conflicting version requirements."""
        file = self.geo / 'model.toml'
        file.write_text(file.read_text().replace('^1.0.0', '^2.0.0'))
        assert 'compatible' in self.bad('lock', self.app)
        assert not self.lock.exists()

    def test_cycle(self: Self) -> None:
        """Reject dependency cycles."""
        with (self.base / 'model.toml').open('a') as f:
            f.write('\n[dependencies]\ngeometry = {path="../geometry",version="*"}\n')
        assert 'cycle' in self.bad('lock', self.app)

    def test_namespace_collision(self: Self) -> None:
        """Detect package namespace collisions."""
        file = self.base / 'src/main.model'
        file.write_text(file.read_text().replace('Foundation', 'Lesson'))
        assert 'duplicate namespace' in self.bad('lock', self.app)

    def test_bad_import(self: Self) -> None:
        """Reject an invalid package import."""
        file = self.app / 'src/main.model'
        file.write_text(file.read_text().replace('pkg.base', 'pkg.hidden'))
        assert 'declared' in self.bad('lock', self.app)

    def test_modified_cache(self: Self) -> None:
        """Detect modified cached contents."""
        self.ok('lock', self.app)
        file = next((self.app / '.model').rglob('main.model'))
        file.write_text(file.read_text() + '\n# edited')
        assert 'integrity' in self.bad('build', self.app)
        assert 'integrity' in self.bad('prove', self.app / 'src/main.model')

    def test_reproducible(self: Self) -> None:
        """Compare independently built archives."""
        self.ok('sync', self.app)
        self.ok('build', self.app)
        archive = next((self.app / 'dist').glob('*.modelpkg'))
        target = self.root / 'installed'
        expected = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.bad('install', archive, '--target', target, '--sha256', '0' * 64)
        assert not target.exists()
        self.ok('install', archive, '--target', target, '--sha256', expected)
        self.bad('install', archive, '--target', target)
        shutil.rmtree(self.geo)
        shutil.rmtree(self.base)
        self.ok('sync', target, '--offline', '--frozen')
        self.ok('build', target)
        assert archive.read_bytes() == (target / 'dist' / archive.name).read_bytes()

    def test_unsafe_entry(self: Self) -> None:
        """Reject unsafe archive paths."""
        archive = self.root / 'bad.modelpkg'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('../bad', 'no')
        self.bad('install', archive, '--target', self.root / 'target')
        assert not (self.root / 'bad').exists()

    @pytest.mark.skipif(not shutil.which('git'), reason='needs Git')
    def test_git_backtracking(self: Self) -> None:
        """Backtrack across Git dependency candidates."""

        def git(*args: str | Path) -> str:
            """
            Invoke Git in the package fixture.

            Parameters
            ----------
            *args : str or Path
                Operands in the order supplied by the caller.

            Returns
            -------
            str
                Captured Git output.
            """
            return subprocess.check_output(
                [
                    'git',
                    '-C',
                    str(self.base),
                    '-c',
                    'user.name=MODEL Test',
                    '-c',
                    'user.email=test@example.invalid',
                    '-c',
                    'commit.gpgSign=false',
                    '-c',
                    'tag.gpgSign=false',
                    *args,
                ],
                text=True,
            ).strip()

        git('init', '-q')
        for v in ('1.2.0', '1.9.0'):
            file = self.base / 'model.toml'
            file.write_text(file.read_text().replace('1.2.0', v))
            git('add', '.')
            git('commit', '-qm', v)
            git('tag', 'v' + v)
        for root in (self.app, self.geo):
            file = root / 'model.toml'
            file.write_text(
                file.read_text()
                .replace('path = "../base"', 'git = "../base"')
                .replace('^1.0.0', '~1.2.0'),
            )
        self.ok('lock', self.app, '--offline')
        base = json.loads(self.lock.read_text())['packages']['base']
        assert base['version'] == '1.2.0'
        assert base['commit'] == git('rev-parse', 'v1.2.0')
        git('tag', '-f', 'v1.2.0', 'HEAD')
        shutil.rmtree(self.app / '.model')
        self.ok('sync', self.app, '--frozen', '--offline')
        assert 'PROVED' in self.ok('test', self.app)

    def test_standard_hashes(self: Self) -> None:
        """Check standard library digests."""
        file = self.base / 'src/main.model'
        file.write_text(file.read_text() + 'imports:\n  stdgeo: std.geometry\n')
        self.ok('lock', self.app)
        data = json.loads(self.lock.read_text())
        stdlib = Path(__file__).resolve().parents[2] / 'modellang_core/stdlib'
        expected = {
            p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in stdlib.glob('*.model')
        }
        assert 'si' in expected
        assert data['standard'] == expected
        data['standard']['geometry'] = '0' * 64
        self.lock.write_text(json.dumps(data))
        self.bad('test', self.app)

    def test_no_network_offline(self: Self) -> None:
        """Prevent network access during offline resolution."""
        from unittest.mock import patch

        file = self.app / 'model.toml'
        file.write_text(
            file.read_text().replace(
                'path = "../base"',
                'git = "https://example.invalid/base.git"',
            ),
        )
        with patch('modellang_core.resolver.git') as git:
            assert 'offline' in self.bad('lock', self.app, '--offline')
            git.assert_not_called()

    def test_root_changes(self: Self) -> None:
        """Detect changes to the root package."""
        self.ok('sync', self.app)
        with (self.app / 'src/main.model').open('a') as stream:
            stream.write('# changed\n')
        assert 'project changed' in self.bad('sync', self.app, '--frozen')
        self.ok('lock', self.app)
        self.ok('test', self.app)


# !SECTION
