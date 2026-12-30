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
from zipfile import ZipFile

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

    def test_dictionary_archive(self: Self) -> None:
        """Resolve a portable dictionary and replay without its archive."""
        publisher = self.root / 'rodents'
        app = self.root / 'jerry'
        manifest = app / 'model.toml'
        cli_output('lock', publisher, '--offline')
        cli_output('build', publisher)
        archive = publisher / 'dist/rodents-1.0.0.modelpkg'
        manifest.write_text(
            manifest.read_text().replace(
                'path = "../rodents"',
                'archive = "../rodents/dist/rodents-1.0.0.modelpkg"',
            ),
        )
        original = archive.read_bytes()
        with ZipFile(archive) as package:
            files = {name: package.read(name) for name in package.namelist()}
        files['src/main.model'] = files['src/main.model'].replace(b'mice', b'rats')
        with ZipFile(archive, 'w') as package:
            for name, data in files.items():
                package.writestr(name, data)
        assert 'dictionary archive lock mismatch' in cli_error('lock', app, '--offline')
        assert not (app / 'model.lock').exists()
        archive.write_bytes(original)
        (publisher / 'src/main.model').unlink()
        cli_output('lock', app, '--offline')
        archive.unlink()
        cli_output('sync', app, '--offline', '--frozen')
        assert 'PROVED' in cli_output('test', app)
        cli_output('build', app)
        copy = self.root / 'installed'
        cli_output('install', app / 'dist/jerry-1.0.0.modelpkg', '--target', copy)
        assert 'Rodents.Mouse' in cli_output(
            'dictionary',
            '--project',
            copy,
            '--define',
            'ratones',
        )
        assert 'PROVED' in cli_output('test', copy)

    def test_dictionary_conflicts(self: Self) -> None:
        """Reject publisher substitutions and disambiguate shared labels."""
        app = self.root / 'jerry'
        manifest = app / 'model.toml'
        original = manifest.read_text()
        manifest.write_text(original.replace('field-club', 'other'))
        assert 'publisher' in cli_error('lock', app, '--offline')
        assert not (app / 'model.lock').exists()
        manifest.write_text(original)
        fauna = self.root / 'fauna/src/main.model'
        fauna.write_text(fauna.read_text().replace('animal | animals', 'animal | mice'))
        cli_output('lock', app, '--offline')
        args = ('dictionary', '--project', app, '--define', 'mice')
        error = cli_error(*args)
        assert (
            'ambiguous' in error
            and 'Fauna.Animal' in error
            and 'Rodents.Mouse' in error
        )
        assert 'Fauna.Animal' in cli_output(*args, '--module', 'pkg.fauna')
        assert 'unknown project dictionary' in cli_error(*args, '--module', 'pkg.other')

    @pytest.mark.parametrize(
        ('field', 'replacement'),
        [
            ('publisher', 'other'),
            ('namespace', 'Other'),
            ('version', '1.0.1'),
            ('source', {'path': '../other'}),
            ('sha256', '0' * 64),
        ],
    )
    def test_dictionary_pins(
        self: Self,
        field: str,
        replacement: str | dict[str, str],
    ) -> None:
        """
        Reject each altered dictionary pin before running a proof.

        Parameters
        ----------
        field : str
            Identity field in the dictionary lock record.
        replacement : str or dict
            Well-formed value inconsistent with the locked inputs.
        """
        app = self.root / 'jerry'
        cli_output('lock', app, '--offline')
        lock = app / 'model.lock'
        doc = json.loads(lock.read_bytes())
        record = doc['packages']['rodents']
        assert record['source'] == {'path': '../rodents'}
        record[field] = replacement
        lock.write_bytes(json.dumps(doc).encode())
        before = lock.read_bytes()
        assert 'rodents' in cli_error('sync', app, '--frozen', '--offline')
        assert 'rodents' in cli_error('prove', app / 'src/main.model')
        assert lock.read_bytes() == before

    def test_dictionary_premises(self: Self) -> None:
        """Reject executable content before locking the consuming project."""
        source = self.root / 'rodents/src/main.model'
        source.write_text(source.read_text() + 'instances:\n  Tom: Mouse\n')
        app = self.root / 'jerry'
        assert (
            'line 16: dictionary files contain declarations and labels only'
            in cli_error('lock', app, '--offline')
        )
        assert not (app / 'model.lock').exists()

    @pytest.mark.skipif(not shutil.which('git'), reason='needs Git')
    @pytest.mark.parametrize('https', [False, True], ids=['local', 'public-private'])
    def test_dictionary_publishers(
        self: Self,
        git: Callable[..., str],
        https: bool,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Replay a proof after both independent publishers go offline.

        Parameters
        ----------
        git : Callable
            Git runner isolated from the user's configuration.
        https : bool
            Route distinct HTTPS origins to isolated local repositories.
        monkeypatch : pytest.MonkeyPatch
            Scope Git URL rewrites to this test.
        """
        app = self.root / 'jerry'
        manifest = app / 'model.toml'
        text = manifest.read_text().replace('path =', 'git =')
        commits = {}
        origins = {'rodents': 'public', 'fauna': 'private'}
        for name in origins:
            repository = partial(git, '-C', str(self.root / name))
            repository('init', '-q')
            repository('add', 'model.toml', 'src/main.model')
            repository('commit', '-qm', name)
            repository('tag', 'v1.0.0')
            commits[name] = repository('rev-parse', 'HEAD')

        if https:
            monkeypatch.setenv('GIT_CONFIG_COUNT', str(len(origins)))
            for index, (name, host) in enumerate(origins.items()):
                url = f'https://{host}.example/{name}.git'
                text = text.replace(f'../{name}', url)
                local = (self.root / name).as_uri()
                monkeypatch.setenv(f'GIT_CONFIG_KEY_{index}', f'url.{local}.insteadOf')
                monkeypatch.setenv(f'GIT_CONFIG_VALUE_{index}', url)
        manifest.write_text(text)
        if https:
            assert 'offline' in cli_error('lock', app, '--offline')
            cli_output('lock', app)
        else:
            cli_output('lock', app, '--offline')
        lock = app / 'model.lock'
        before = lock.read_bytes()
        records = json.loads(before)['packages']
        for name, commit in commits.items():
            assert records[name]['commit'] == commit
            assert records[name]['kind'] == 'dictionary'
            (self.root / name).rename(self.root / f'away-{name}')
        assert records['fauna']['publisher'] == 'nature-museum'
        source = app / 'src/main.model'
        assert 'PROVED' in cli_output('prove', source, '--certificate')
        with patch('modellang_core.distribution.resolver.git') as fetch:
            cli_output('sync', app, '--frozen', '--offline')
            (term,) = json.loads(
                cli_output(
                    'dictionary',
                    '--project',
                    app,
                    '--define',
                    'mice',
                    '--json',
                ),
            )
            assert term['publisher'] == 'field-club'
            assert term['name'] == 'Rodents.Mouse'
            assert term['source'] == 'Field Club glossary'
            assert 'VERIFIED' in cli_output(
                'verify',
                source.with_suffix('.modelproof'),
                '--against',
                source,
            )
            snapshot = app / '.model/packages' / records['fauna']['sha256']
            snapshot.rename(app / 'unavailable')
            assert 'missing package fauna' in cli_error('prove', source)
            assert 'missing package fauna' in cli_error('dictionary', '--project', app)
            fetch.assert_not_called()
        assert lock.read_bytes() == before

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

    def test_frozen_source_conflict(self: Self) -> None:
        """Reject a conflicting transitive edge even on a cache hit."""
        cli_output('lock', self.app, '--offline')
        doc = json.loads(self.lock.read_bytes())
        records = doc['packages']
        manifest = (self.geo / 'model.toml').read_bytes()
        altered = Package(
            manifest.replace(b'../base', b'../other'),
            (self.geo / 'src/main.model').read_bytes(),
        )
        records['geometry'] = altered.record()
        cache = self.app / '.model/packages' / altered.digest
        (cache / 'src').mkdir(parents=True)
        (cache / 'model.toml').write_bytes(altered.manifest)
        (cache / 'src/main.model').write_bytes(altered.source)
        self.lock.write_bytes(json.dumps(doc).encode())
        with patch.object(Resolver, 'candidates') as fetch:
            error = cli_error('sync', self.app, '--frozen', '--offline')
            assert 'geometry requires base from a conflicting source' in error
            fetch.assert_not_called()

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

    def test_private_source_backtracking(self: Self) -> None:
        """Never try a public mirror after a private dependency fails."""
        self.manifest.write_text(
            '[package]\nname="lesson"\nversion="1.0.0"\n[dependencies]\n'
            'rules={git="https://example.org/rules",version="*"}\n',
        )
        self.main.write_text('ontology: Lesson\nversion: 1\n')
        versions = [
            Package(
                (
                    f'[package]\nname="rules"\nversion="{version}"\n[dependencies]\n'
                    f'rodents={{git="https://{host}.example/rodents",'
                    'publisher="field-club",version="*"}\n'
                ).encode(),
                b'ontology: Rules\nversion: 1\n',
                commit='a' * 40,
            )
            for version, host in [('2.0.0', 'private'), ('1.0.0', 'public')]
        ]
        with patch.object(
            Resolver,
            'candidates',
            side_effect=[iter(versions), ValueError('missing private package')],
        ) as fetch:
            error = cli_error('lock', self.app)
        assert 'missing private package' in error
        assert 'conflicting source' in error
        assert [call.args[0] for call in fetch.call_args_list] == [
            ('git', 'https://example.org/rules'),
            ('git', 'https://private.example/rodents'),
        ]
        assert not self.lock.exists()

    def test_transitive_dictionary(self: Self) -> None:
        """Use project sources for shared dictionaries and replay offline."""
        app = self.root / 'jerry'
        manifest = app / 'model.toml'
        manifest.write_text(
            manifest.read_text()
            + 'classification = {path="../classification",version="*"}\n',
        )
        rules = self.root / 'classification'
        (rules / 'src').mkdir(parents=True)
        requirements = rules / 'model.toml'
        requirements.write_text(
            '[package]\nname="classification"\nversion="1.0.0"\n[dependencies]\n'
            'rodents={source="project",publisher="field-club",version="~1.0.0"}\n'
            'fauna={source="project",publisher="nature-museum",version="*"}\n',
        )
        source = app / 'src/main.model'
        original = source.read_text()
        header, body = original.split('instances:')
        instances, body = body.split('rules:')
        statements, proofs = body.split('proofs:')
        (rules / 'src/main.model').write_text(
            header.replace('Lesson', 'Classification') + 'rules:' + statements,
        )
        source.write_text(
            header
            + '  c: pkg.classification\ninstances:'
            + instances
            + 'proofs:'
            + proofs,
        )
        requirements_text = requirements.read_text()
        requirements.write_text(requirements_text.replace('field-club', 'other'))
        assert 'explicit project source' in cli_error('lock', app, '--offline')
        requirements.write_text(requirements_text.replace('~1.0.0', '~2.0.0'))
        assert 'requires rodents ~2.0.0' in cli_error('lock', app, '--offline')
        requirements.write_text(requirements_text)
        cli_output('lock', app, '--offline')
        lock = app / 'model.lock'
        before = lock.read_bytes()
        assert 'PROVED' in cli_output('prove', source, '--certificate')
        certificate = source.with_suffix('.modelproof')
        proof = certificate.read_bytes()
        payload = json.loads(proof)['payload']
        evidence = payload['provenance']
        modules = evidence['manifest']['modules']
        records = json.loads(before)['packages']
        assert (
            modules['Classification']['package']['sha256']
            == records['classification']['sha256']
        )
        first, second = payload['claims'][0]['steps']
        assert first[:2] == ['Classification.mouse_mammal', [0]]
        assert second[:2] == ['Classification.mammal_animal', [1]]
        assert evidence['rules'][first[0]] == ['Rodents']
        assert evidence['rules'][second[0]] == ['Fauna', 'Rodents']
        for folder in (rules, self.root / 'rodents', self.root / 'fauna'):
            folder.rename(self.root / f'away-{folder.name}')
        with patch.object(Resolver, 'candidates') as fetch:
            cli_output('sync', app, '--frozen', '--offline')
            assert 'VERIFIED' in cli_output('verify', certificate, '--against', source)
            cli_output('prove', source, '--certificate')
            fetch.assert_not_called()
        assert lock.read_bytes() == before
        assert certificate.read_bytes() == proof


# !SECTION
