"""
:mod:`tests.integration.test_i_packages` module.

Test offline package resolution and installation.

Notes
-----
Exercise frozen installs, dependency conflicts, and cyclic imports.
"""

import hashlib
import json
import shutil
import subprocess
import zipfile
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.resolver import Package, Resolver
from tests import ROOT
from tests.support.cli import cli_error, cli_output

# SECTION: CONSTANTS


BASE_PATH = 'path = "../base"'
GEOMETRY_PATH = 'path = "../geometry"'
MANIFEST = 'lesson/model.toml'


# !SECTION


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

    def generate_docs(self: Self) -> str:
        """
        Lock the local lesson and generate its package documentation.

        Returns
        -------
        str
            Markdown for the current entry source and dependencies.
        """
        cli_output('lock', self.app, '--offline')
        cli_output('docs', self.app)
        return (self.app / 'dist/ontology.md').read_text(encoding='utf8')

    def test_cycle(self: Self) -> None:
        """Reject dependency cycles."""
        with (self.base / 'model.toml').open('a') as f:
            f.write('\n[dependencies]\ngeometry = {path="../geometry",version="*"}\n')
        assert 'cycle' in cli_error('lock', self.app)

    def test_diamond(self: Self) -> None:
        """Resolve a diamond dependency graph."""
        cli_output('lock', self.app)
        packages = json.loads(self.lock.read_bytes())['packages']
        assert packages.keys() == {'base', 'geometry', 'lesson'}
        assert 'PROVED' in cli_output('prove', self.main)
        assert 'PROVED' in cli_output('test', self.app)
        cli_output('docs', self.app)
        docs = (self.app / 'dist/ontology.md').read_text(encoding='utf-8')
        assert 'Foundation.Polygon' in docs
        assert '## Requests\n\n- `prove ' in docs
        assert 'base 1.2.0' in cli_output('tree', self.app)

    @pytest.mark.parametrize(
        ('example', 'requests'),
        [
            (
                'modal/weather',
                (
                    'prove Actual / necessarily Cloudy',
                    'prove Alternative / actually Raining',
                    'law □P ⇒ □□P',
                    'scenario WetGround / GroundWet',
                ),
            ),
            ('temporal/geometry', ('prove Euclidean / TriangleAngleSum = 180',)),
            ('temporal/intervals', ('temporal Opening starts Term',)),
            ('induction/triangular', ('induction triangular_formula',)),
            (
                'probability/manufacturing',
                (
                    'infer Manufacturing / Defective',
                    'prove posterior(Manufacturing) = 19/68',
                ),
            ),
        ],
    )
    def test_docs_domain_requests(
        self: Self,
        example: str,
        requests: tuple[str, ...],
    ) -> None:
        """
        Preserve scope and expression without printing a verdict.

        Parameters
        ----------
        example : str
            Relative stem of a runnable entry ontology.
        requests : tuple of str
            Representative requests from its source.
        """
        self.manifest.write_text(
            '[package]\nname = "lesson"\nversion = "1.0.0"\n',
            encoding='utf8',
        )
        shutil.copyfile(ROOT / f'examples/{example}.model', self.main)
        docs = self.generate_docs()
        section = docs.split('## Requests\n\n')[1].splitlines()
        for request in requests:
            assert section.count(f'- `{request}`') == 1
        assert 'PROVED' not in docs

    def test_docs_mixed_requests(self: Self) -> None:
        """Keep evaluation labels and mixed proof requests in source order."""
        source = (ROOT / 'examples/reasoning.model').read_text(encoding='utf8')
        self.main.write_text(
            source.replace('  forecast:', '  quarter: 1 / 4\n  forecast:'),
            encoding='utf8',
        )
        docs = self.generate_docs()
        assert docs.split('## Requests\n\n')[1].splitlines() == [
            '- `evaluate uncertainty`',
            '- `evaluate quarter`',
            '- `evaluate forecast`',
            '- `evaluate warmth`',
            '- `prove entropy(Sunny) = 2 * probability(Sunny)`',
            '- `prove degree(Warm, 24) = 3/5`',
        ]

    def test_docs_private_requests(self: Self) -> None:
        """Keep a dependency's requests out of the root package guide."""
        with (self.base / 'src/main.model').open('a', encoding='utf8') as stream:
            stream.write('evaluate:\n  private_value: 1 / 4\n')
        docs = self.generate_docs()
        assert 'Foundation.Polygon' in docs
        assert 'private_value' not in docs

    def test_docs_propositions(self: Self) -> None:
        """List qualified propositions without claiming a proof succeeded."""
        example = ROOT / 'examples/logic/affirming-the-consequent.model'
        shutil.copyfile(example, self.main)
        docs = self.generate_docs()
        assert (
            '## Propositions\n\n- `AffirmingTheConsequent.P`\n'
            '- `AffirmingTheConsequent.Q`' in docs
        )
        assert '`theorem AffirmingTheConsequent.converse`' in docs
        assert 'PROVED' not in docs
        assert 'UNKNOWN' in cli_output('test', self.app, expected=1)

    def test_docs_requests(self: Self) -> None:
        """Preserve query labels, linked conditions, and evaluation names."""
        with self.main.open('a', encoding='utf8') as source:
            source.write("""
queries:
  polygons:
    select: ?shape
    where:
      - ?shape is_a g.Square
      - ?shape is_a b.Polygon
evaluate:
  quarter: 1 / 4
""")
        docs = self.generate_docs()
        assert (
            '- `polygons: select ?shape where ?shape is_a Geometry.Square'
            ' ∧ ?shape is_a Foundation.Polygon`' in docs
        )
        assert '- `evaluate quarter`' in docs
        assert '1/4' not in docs
        assert 'Lesson.S' in cli_output('test', self.app)

    def test_docs_uncertain(self: Self) -> None:
        """Identify tentative memberships by their qualified claim labels."""
        shutil.copyfile(ROOT / 'examples/advanced/socrates.model', self.main)
        docs = self.generate_docs()
        assert (
            '`Example.uncertain_1: possible Example.Socrates is_a Example.Musician`'
            in docs
        )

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

    def test_git_timeout(self: Self) -> None:
        """Report a Git timeout without leaving a partial lock."""
        data = self.manifest.read_text(encoding='utf-8')
        local = data.replace(BASE_PATH, 'git = "../base"')
        self.manifest.write_text(local, encoding='utf-8')
        timeout = subprocess.TimeoutExpired('git', 90)
        with patch('modellang_core.resolver.subprocess.run', side_effect=timeout):
            assert 'Git request timed out' in cli_error('lock', self.app, '--offline')
        assert not self.lock.exists()

    def test_init(self: Self) -> None:
        """Initialize a package workspace."""
        folder = self.root / 'new-project'
        cli_output('init', folder)
        cli_error('init', folder)
        cli_error('sync', folder, '--frozen')
        cli_output('sync', folder)
        cli_output('test', folder)

    def test_init_invalid_inputs(self: Self) -> None:
        """Reject an empty name or blocked source directory before writing."""
        folder = self.root / 'starter'
        assert 'package name' in cli_error('init', folder, '--name', '')
        assert not folder.exists()
        folder.mkdir()
        source = folder / 'src'
        source.write_text('existing file', encoding='utf8')
        assert 'src must be a directory' in cli_error('init', folder)
        assert source.read_text(encoding='utf8') == 'existing file'
        assert not (folder / 'model.toml').exists()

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
        with patch('modellang_core.resolver.git') as git:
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

    def test_reproducible(self: Self) -> None:
        """Compare independently built archives."""
        cli_output('sync', self.app)
        cli_output('build', self.app)
        (archive,) = (self.app / 'dist').glob('*.modelpkg')
        target = self.root / 'installed'
        expected = hashlib.sha256(archive.read_bytes()).hexdigest()
        cli_error('install', archive, '--target', target, '--sha256', '0' * 64)
        assert not target.exists()
        cli_output('install', archive, '--target', target, '--sha256', expected.upper())
        cli_error('install', archive, '--target', target)
        shutil.rmtree(self.geo)
        shutil.rmtree(self.base)
        cli_output('sync', target, '--offline', '--frozen')
        cli_output('build', target)
        assert archive.read_bytes() == (target / 'dist' / archive.name).read_bytes()

    def test_root_changes(self: Self) -> None:
        """Detect changes to the root package."""
        cli_output('sync', self.app)
        with self.main.open('a', encoding='utf-8') as stream:
            stream.write('# changed\n')
        assert 'project changed' in cli_error('sync', self.app, '--frozen')
        cli_output('lock', self.app)
        cli_output('test', self.app)

    def test_standard_hashes(self: Self) -> None:
        """Check standard library digests."""
        file = self.base / 'src/main.model'
        file.write_bytes(file.read_bytes() + b'imports:\n  stdgeo: std.geometry\n')
        cli_output('lock', self.app)
        data = json.loads(self.lock.read_bytes())
        stdlib = ROOT / 'modellang_core/stdlib'
        expected = {
            p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in stdlib.glob('*.model')
        }
        assert 'si' in expected
        assert data['standard'] == expected
        data['standard']['geometry'] = '0' * 64
        self.lock.write_text(json.dumps(data))
        cli_error('test', self.app)

    def test_unsafe_entry(self: Self) -> None:
        """Reject unsafe archive paths."""
        archive = self.root / 'bad.modelpkg'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('../bad', 'no')
        cli_error('install', archive, '--target', self.root / 'target')
        assert not (self.root / 'bad').exists()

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
        with patch('modellang_core.resolver.git') as git:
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
