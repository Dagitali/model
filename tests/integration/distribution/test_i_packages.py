"""
:mod:`tests.integration.distribution.test_i_packages` module.

Check project commands, generated documentation, and reproducible builds.
"""

import hashlib
import json
import shutil
from typing import Self

import pytest

from tests import ROOT
from tests.support.cli import cli_error, cli_output
from tests.support.package_workspace import PackageWorkspace

# SECTION: TESTS


class TestPackages(PackageWorkspace):
    """Exercise project commands, documentation, and bundled module hashes."""

    # SECTION: INSTANCE METHODS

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

    # !SECTION

    # SECTION: TESTS

    def test_conflicting_assumptions(self: Self) -> None:
        """Leave the previous lock intact when a witness breaks consistency."""
        app = self.root / 'jerry'
        source = app / 'src/main.model'
        cli_output('lock', app, '--offline')
        lock = app / 'model.lock'
        before = lock.read_bytes()
        with source.open('a', encoding='utf8') as stream:
            stream.write(
                'axioms:\n  exclusion: forall ?x. r.Mouse(?x) implies not r.Mammal(?x)\n',
            )
        error = cli_error('lock', app, '--offline')
        assert 'Lesson.mouse_mammal' in error and 'Lesson.exclusion' in error
        assert lock.read_bytes() == before

    def test_conflicting_dictionaries(self: Self) -> None:
        """Reject conflicting term kinds even in unused dependencies."""
        app = self.root / 'jerry'
        (app / 'src/main.model').write_text(
            'ontology: Client\nversion: 1\n',
            encoding='utf8',
        )
        source = self.root / 'fauna/src/main.model'
        text = source.read_text(encoding='utf8').replace('classes:', 'individuals:')
        source.write_text(
            text + 'uris:\n  Animal: urn:model:Rodents:Mouse\n',
            encoding='utf8',
        )
        error = cli_error('lock', app, '--offline')
        assert 'incompatible signatures' in error
        assert 'Fauna.Animal' in error and 'Rodents.Mouse' in error
        assert not (app / 'model.lock').exists()
        assert not (app / '.model').exists()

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

    # !SECTION


# !SECTION
