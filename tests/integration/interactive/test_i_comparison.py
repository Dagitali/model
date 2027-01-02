"""
:mod:`tests.integration.interactive.test_i_comparison` module.

Compare local imports and independently locked packages through the explorer.
"""

import shutil
from typing import Self

from modellang_core import explore, explorer_html
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_output, invoke_json
from tests.support.package_workspace import PackageWorkspace

# SECTION: CONSTANTS


BEFORE = EXAMPLES / 'explorer/before/lesson.model'
AFTER = EXAMPLES / 'explorer/after/lesson.model'


# !SECTION


# SECTION: TESTS


class TestComparison:
    """Inspect source changes, missing premises, and independent findings."""

    def test_dependency_update(self: Self) -> None:
        """Explain lost ground and named consequences of an import edit."""
        assert BEFORE.read_bytes() == AFTER.read_bytes()
        data = invoke_json(dict, 'explore', BEFORE, '--compare', AFTER, '--json')
        report = data['comparison']
        assert list(report['modules']) == ['Animals']
        assert len(report['changes']) == 3
        for row in report['changes']:
            assert row['lostSupport']
            assert row['before'] == 'PROVED'
            assert row['after'] == 'UNKNOWN'
            assert row['missingPremises'] == ['rule Animals.mouse_mammal']
        assert report['changes'][0]['candidates'] == [
            dict(
                rule='Animals.mammal_animal',
                premise='Lesson.Jerry is a Animals.Mammal',
            ),
        ]
        assert report['after']['redundantRules'] == [
            'Animals.also_animal',
            'Animals.mammal_animal',
        ]
        assert not report['before']['emptyClasses']
        (empty,) = report['after']['emptyClasses']
        assert empty.startswith('Animals.Myth:')
        graph = data['views'][0]
        assert graph['title'] == 'Comparison'
        assert sum(edge['label'] == 'missing' for edge in graph['edges']) == 3
        assert '3 lost support' in explorer_html(data)

    def test_restored_support(self: Self) -> None:
        """Reverse the comparison without reversing the proof semantics."""
        data = explore(AFTER, compare=BEFORE)
        report = checked_field(data, 'comparison', dict)
        assert len(report['changes']) == 3
        assert all(
            c['after'] == 'PROVED' and not c['lostSupport'] for c in report['changes']
        )

    def test_unchanged(self: Self) -> None:
        """Preserve gaps for open goals even without a version change."""
        data = explore(AFTER, compare=AFTER)
        report = checked_field(data, 'comparison', dict)
        assert not report['changes']
        assert not report['modules']
        assert report['unresolved'][0]['candidates'][0]['rule'].startswith('Animals.')


class TestPackageComparison(PackageWorkspace):
    """Read both package trees from their own offline locks."""

    def test_pin(self: Self) -> None:
        """Show which package version removed an inherited membership."""
        updated = shutil.copytree(self.root, self.root.parent / 'updated')
        geometry = updated / 'geometry'
        source = geometry / 'src/main.model'
        source.write_text(
            source.read_text(encoding='utf8').partition('is_a:')[0],
            encoding='utf8',
        )
        manifest = geometry / 'model.toml'
        manifest.write_text(
            manifest.read_text(encoding='utf8').replace('0.4.2', '0.4.3'),
            encoding='utf8',
        )
        for app in (self.app, updated / 'lesson'):
            cli_output('lock', app, '--offline')
        data = explore(self.main, compare=updated / 'lesson/src/main.model')
        report = checked_field(data, 'comparison', dict)
        pins = report['modules']['Geometry']
        assert pins['before']['version'] == '0.4.2'
        assert pins['after']['version'] == '0.4.3'
        assert pins['before']['packageSha256'] != pins['after']['packageSha256']
        assert report['changes'][0]['lostSupport']
        assert str(self.root) not in explorer_html(data)


# !SECTION
