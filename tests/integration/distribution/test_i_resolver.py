"""
:mod:`tests.integration.distribution.test_i_resolver` module.

Check version backtracking, source selection, and frozen Git replay.
"""

import json
import shutil
import subprocess
from collections.abc import Callable
from functools import partial
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.distribution.resolver import Package, Resolver
from tests.support.cli import cli_error, cli_output
from tests.support.package_workspace import MANIFEST, PackageWorkspace

# SECTION: CONSTANTS


BASE_PATH = 'path = "../base"'
GEOMETRY_PATH = 'path = "../geometry"'


# !SECTION


# SECTION: TESTS


class TestResolver(PackageWorkspace):
    """Check version constraints, dependency conflicts, and Git snapshots."""

    def test_cycle(self: Self) -> None:
        """Reject dependency cycles."""
        with (self.base / 'model.toml').open('a') as f:
            f.write('\n[dependencies]\ngeometry = {path="../geometry",version="*"}\n')
        assert 'cycle' in cli_error('lock', self.app)

    @pytest.mark.skipif(not shutil.which('git'), reason='needs Git')
    def test_equivalent_locks(
        self: Self,
        git: Callable[..., str],
    ) -> None:
        """
        Replay identical package contents from path and Git dependencies.

        Parameters
        ----------
        git : Callable
            Git runner isolated from the user's configuration.
        """
        source = self.base / 'src/main.model'
        source.write_bytes(source.read_bytes() + b'imports:\n  geo: std.geometry\n')
        repository = partial(git, '-C', str(self.base))
        repository('init', '-q')
        repository('add', 'model.toml', 'src/main.model')
        repository('commit', '-qm', 'Base')
        repository('tag', 'v1.2.0')
        commit = repository('rev-parse', 'HEAD')

        cli_output('lock', self.app, '--offline')
        local_lock = self.lock.read_bytes()
        local = json.loads(local_lock)
        cli_output('sync', self.app, '--offline', '--frozen')
        assert self.lock.read_bytes() == local_lock
        result = cli_output('test', self.app)
        assert 'PROVED' in result

        for path in (self.manifest, self.geo / 'model.toml'):
            manifest = path.read_text(encoding='utf8')
            path.write_text(
                manifest.replace(BASE_PATH, 'git = "../base"'),
                encoding='utf8',
            )
        shutil.rmtree(self.app / '.model')
        cli_output('lock', self.app, '--offline')
        git_lock = self.lock.read_bytes()
        pinned = json.loads(git_lock)
        assert 'geometry' in local['standard']
        assert pinned['standard'] == local['standard']
        assert pinned['packages']['base'] == {
            **local['packages']['base'],
            'commit': commit,
        }

        # Replay using only installed snapshots, with both sources unavailable.
        self.base.rename(self.root / 'hidden-base')
        self.geo.rename(self.root / 'hidden-geometry')
        with patch('modellang_core.distribution.resolver.git') as fetch:
            cli_output('sync', self.app, '--offline', '--frozen')
            assert cli_output('test', self.app) == result
            fetch.assert_not_called()
        assert self.lock.read_bytes() == git_lock

    def test_git_timeout(self: Self) -> None:
        """Report a Git timeout without leaving a partial lock."""
        data = self.manifest.read_text(encoding='utf-8')
        local = data.replace(BASE_PATH, 'git = "../base"')
        self.manifest.write_text(local, encoding='utf-8')
        timeout = subprocess.TimeoutExpired('git', 90)
        with patch(
            'modellang_core.distribution.resolver.subprocess.run',
            side_effect=timeout,
        ):
            assert 'Git request timed out' in cli_error('lock', self.app, '--offline')
        assert not self.lock.exists()

    def test_offline_git_snapshot(self: Self) -> None:
        """Distinguish a missing pin from a missing installed snapshot."""
        self.manifest.write_text(
            '[package]\nname = "lesson"\nversion = "1.0.0"\n'
            '[dependencies]\nbase = {version = "*", git = "https://example.invalid/base"}\n',
            encoding='utf8',
        )
        self.main.write_text(
            'ontology: Lesson\nversion: 1\nimports:\n  b: pkg.base\n',
            encoding='utf8',
        )
        snapshot = Package(
            (self.base / 'model.toml').read_bytes(),
            (self.base / 'src/main.model').read_bytes(),
            commit='a' * 40,
        )
        with patch.object(Resolver, 'candidates', return_value=iter([snapshot])):
            cli_output('lock', self.app)
        lock = self.lock.read_bytes()
        with patch('modellang_core.distribution.resolver.git') as git:
            cli_output('sync', self.app, '--offline', '--frozen')
            assert 'resolve HTTPS Git tags offline' in cli_error(
                'lock',
                self.app,
                '--offline',
            )
            shutil.rmtree(self.app / '.model')
            assert 'missing locked snapshot' in cli_error(
                'sync',
                self.app,
                '--offline',
                '--frozen',
            )
            git.assert_not_called()
        assert self.lock.read_bytes() == lock

    @pytest.mark.parametrize(
        ('relative', 'original', 'replacement', 'reason'),
        [
            ('geometry/model.toml', '^1.0.0', '^2.0.0', 'requires base ^2.0.0'),
            ('geometry/model.toml', '../base', '../other', 'geometry requires base'),
            ('base/src/main.model', 'Foundation', 'Lesson', 'duplicate namespace'),
            ('lesson/src/main.model', 'pkg.base', 'pkg.hidden', 'must be declared'),
            (MANIFEST, GEOMETRY_PATH, 'git = "../missing"', 'missing Git'),
            (MANIFEST, BASE_PATH, 'git = "http://example.invalid"', 'HTTPS'),
            (MANIFEST, BASE_PATH, 'git = "https://example.invalid"', 'offline'),
        ],
    )
    def test_invalid_dependency(
        self: Self,
        relative: str,
        original: str,
        replacement: str,
        reason: str,
    ) -> None:
        """
        Reject conflicting sources, versions, namespaces, and bad imports.

        Parameters
        ----------
        relative, original, replacement, reason : str
            Fixture path, source edit, and expected lock diagnostic.
        """
        path = self.root / relative
        source = path.read_text(encoding='utf-8')
        assert original in source
        path.write_text(source.replace(original, replacement), encoding='utf-8')
        with patch('modellang_core.distribution.resolver.git') as git:
            assert reason in cli_error('lock', self.app, '--offline')
            git.assert_not_called()
        assert not self.lock.exists()

    @pytest.mark.skipif(not shutil.which('git'), reason='needs Git')
    def test_git_backtracking(
        self: Self,
        git: Callable[..., str],
    ) -> None:
        """
        Backtrack across Git dependency candidates.

        Parameters
        ----------
        git : Callable
            Isolated command runner for the package fixture.
        """
        repository = partial(git, '-C', str(self.base))
        repository('init', '-q')
        file = self.base / 'model.toml'
        manifest = file.read_text(encoding='utf-8')
        for v in ('1.2.0', '1.9.0'):
            file.write_text(manifest.replace('1.2.0', v), encoding='utf-8')
            repository('add', '.')
            repository('commit', '-qm', v)
            repository('tag', 'v' + v)
        for file in (self.manifest, self.geo / 'model.toml'):
            text = file.read_text(encoding='utf-8').replace(
                BASE_PATH,
                'git = "../base"',
            )
            file.write_text(text.replace('^1.0.0', '~1.2.0'), encoding='utf-8')
        cli_output('lock', self.app, '--offline')
        original = self.lock.read_bytes()
        base = json.loads(original)['packages']['base']
        assert base['version'] == '1.2.0'
        assert base['commit'] == repository('rev-parse', 'v1.2.0')
        # A pinned lookup can reuse the clone from tag discovery.
        resolver = Resolver(self.root, offline=True)
        source = ('git', str(self.base))
        assert [p.version for p in resolver.candidates(source)] == ['1.9.0', '1.2.0']
        pinned = next(resolver.candidates(source, base['commit']))
        assert pinned.record() == base
        assert len(resolver.repos) == 1
        # A moved tag invalidates fresh resolution but leaves the pin usable.
        repository('tag', '-f', 'v1.2.0', 'HEAD')
        error = cli_error('lock', self.app, '--offline')
        assert 'tag and manifest versions disagree' in error
        assert self.lock.read_bytes() == original
        shutil.rmtree(self.app / '.model')
        cli_output('sync', self.app, '--frozen', '--offline')
        assert 'PROVED' in cli_output('test', self.app)


# !SECTION
