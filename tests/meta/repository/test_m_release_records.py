"""
:mod:`tests.meta.repository.test_m_release_records` module.

Exercise release record preparation in a disposable documentation tree.
"""

import re
import shutil
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from tools.release_policy import main, records
from tools.release_records import (
    ARCHIVE,
    CHANGELOG,
    README,
    ROADMAP,
    Note,
    read_notes,
    render_records,
    update_archive,
)
from tools.release_version import verify_runtime

from . import ROOT

# SECTION: FIXTURES


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """
    Copy published records and add a candidate with pending validation.

    Parameters
    ----------
    tmp_path : Path
        Isolated project root.

    Returns
    -------
    Path
        Checkout containing one additional authored note.
    """
    (tmp_path / 'uv.lock').write_text(
        '[[package]]\nname = "modellang-core"\nversion = "9.3.0rc2"\n'
        'source = { editable = "." }\n',
    )
    for name in ('sdk/node/package.json', 'editors/vscode/package.json'):
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.write_text('{"version":"9.3.0-rc.2"}')
    shutil.copytree(ROOT / 'docs/releases', tmp_path / 'docs/releases')
    for name in (CHANGELOG, README, ROADMAP, 'RELEASE.md'):
        shutil.copyfile(ROOT / name, tmp_path / name)
    (tmp_path / 'pyproject.toml').write_text('[project]\nversion = "9.3.0rc2"\n')
    (tmp_path / 'docs/releases/v9.3.0-rc.2.md').write_text(
        '# MODEL v9.3.0-rc.2\n\n2030-02-03 — Improve\nnavigation.\nAdd links.\n\n'
        '## Highlights\n\nNew navigation.\n\n'
        '## Compatibility and Configuration\n\nNo migration.\n\n'
        '## Validation\n\nPending hosted checks.\n\n'
        '## Deployment and Rollback\n\nRestore the previous checkout.\n',
        encoding='utf8',
    )
    return tmp_path


# !SECTION


# SECTION: TESTS


class TestReleaseRecords:
    """Keep authored history separate from derived release navigation."""

    @pytest.mark.parametrize('extra', [0, 1], ids=['exact-fit', 'wrap'])
    def test_archive_reference(
        self: Self,
        extra: int,
    ) -> None:
        """
        Keep the changelog reference intact at the archive width boundary.

        Parameters
        ----------
        extra : int
            Characters beyond the last column of a single-line entry.
        """
        archive = (ROOT / ARCHIVE).read_text(encoding='utf8')
        prefix = '- [MODEL v9.3.0-rc.2] — 2030-02-03.  '
        link = '[changes for v9.3.0-rc.2].'
        summary = 'x' * (100 - len(prefix + '  See ' + link) + extra)
        note = Note('9.3.0-rc.2', '2030-02-03', summary)
        notes = [*read_notes(ROOT, {}), note]
        result = update_archive(archive, notes)
        separator = '\n  ' if extra else ' '
        assert prefix + summary + '  See' + separator + link in result
        assert update_archive(result, notes) == result

    @pytest.mark.parametrize(
        ('name', 'line', 'error'),
        [
            (CHANGELOG, re.compile(r'## \[\d'), 'Duplicate version'),
            (ARCHIVE, re.compile(r'- \[MODEL v\d'), 'Duplicate version'),
            (ROADMAP, re.compile(r'\| \d'), 'Duplicate version'),
            (CHANGELOG, '## [9.3.0-rc.2] - 2030-02-04', 'Conflicting date'),
            (ARCHIVE, '- [MODEL v9.3.0-rc.2] — 2030-02-04.', 'Conflicting date'),
            (README, '## Release Status', 'Expected one section'),
            ('docs/releases/v9.3.0-rc.2.md', '# MODEL v9.3.0-rc.2', 'Duplicate'),
        ],
    )
    def test_conflicts(
        self: Self,
        checkout: Path,
        name: str,
        line: str | re.Pattern[str],
        error: str,
    ) -> None:
        """
        Reject conflicting records before changing any output.

        Parameters
        ----------
        checkout : Path
            Prepared documentation tree.
        name : str
            File to modify.
        line : str or re.Pattern
            Conflicting text or pattern selecting an existing row to duplicate.
        error : str
            Expected diagnostic.
        """
        path = checkout / name
        if isinstance(line, re.Pattern):
            rows = path.read_text(encoding='utf8').splitlines()
            line = next(filter(line.match, rows))
        path.write_bytes(line.encode() + b'\n' + path.read_bytes())
        before = {p: p.read_bytes() for p in checkout.rglob('*.md')}
        with pytest.raises(ValueError, match=error):
            render_records(checkout, '9.3.0-rc.2', write=True)
        assert all(p.read_bytes() == original for p, original in before.items())

    def test_duplicate_entries(
        self: Self,
        checkout: Path,
    ) -> None:
        """
        Reject duplicate contents on check and repair them on explicit sync.

        Parameters
        ----------
        checkout : Path
            Disposable release tree.
        """
        render_records(checkout, '9.3.0-rc.2', write=True)
        path = checkout / CHANGELOG
        clean = path.read_bytes()
        links = re.search(rb'^- \[\\\[\d.*\n', clean, re.M)
        assert links is not None
        duplicate = clean.replace(links[0], links[0] * 2)
        path.write_bytes(duplicate)
        with pytest.raises(ValueError, match='Duplicate version'):
            render_records(checkout, '9.3.0-rc.2', check=True)
        render_records(checkout, '9.3.0-rc.2')
        assert path.read_bytes() == duplicate
        render_records(checkout, '9.3.0-rc.2', write=True)
        assert path.read_bytes() == clean

    @pytest.mark.parametrize('fence', ['````', '~~~'])
    def test_fenced_examples(
        self: Self,
        checkout: Path,
        fence: str,
    ) -> None:
        """
        Ignore sample releases throughout synchronization and validation.

        Parameters
        ----------
        checkout : Path
            Disposable release tree.
        fence : str
            Markdown code fence delimiter.
        """
        example = (
            f'{fence}markdown\n## Unreleased\n## Release Status\n'
            '## Delivered Milestones\n## Planned Releases\n'
            '## [9.3.0-rc.2] - 1999-01-01\n'
            '- [MODEL v9.3.0-rc.2] — 1999-01-01.\n'
            '| 9.3.0-rc.2 | Example | [MODEL v9.3.0-rc.2] |\n'
            '[release badge]: sample\n# MODEL v1.2.3\n## Validation\n'
            f'{fence}\n'
        ).encode()
        for name in (
            CHANGELOG,
            ARCHIVE,
            README,
            ROADMAP,
            'docs/releases/v9.3.0-rc.2.md',
        ):
            path = checkout / name
            path.write_bytes(example + path.read_bytes())
        render_records(checkout, '9.3.0-rc.2', write=True)
        assert records(checkout) == '9.3.0-rc.2'
        for name in (CHANGELOG, ARCHIVE, README, ROADMAP):
            assert (checkout / name).read_bytes().startswith(example)

    @pytest.mark.parametrize(
        ('name', 'heading'),
        [
            (CHANGELOG, 'Unreleased'),
            (ARCHIVE, 'Reading the Records'),
            (ROADMAP, 'Delivered Milestones'),
            (README, 'Release Status'),
        ],
    )
    @pytest.mark.parametrize('copies', [0, 2])
    def test_invalid_sections(
        self: Self,
        checkout: Path,
        name: str,
        heading: str,
        copies: int,
    ) -> None:
        """
        Reject missing or ambiguous section boundaries before writing.

        Parameters
        ----------
        checkout : Path
            Disposable release tree.
        name, heading : str
            Document and heading to alter.
        copies : int
            Number of heading occurrences after editing.
        """
        path = checkout / name
        title = f'## {heading}\n'.encode()
        path.write_bytes(path.read_bytes().replace(title, title * copies))
        before = {p: p.read_bytes() for p in checkout.rglob('*.md')}
        with pytest.raises(ValueError, match=heading):
            render_records(checkout, '9.3.0-rc.2', write=True)
        assert all(p.read_bytes() == original for p, original in before.items())

    @pytest.mark.parametrize(
        'name',
        ['uv.lock', 'sdk/node/package.json', 'editors/vscode/package.json'],
    )
    def test_manifest_drift(
        self: Self,
        checkout: Path,
        name: str,
    ) -> None:
        """
        Identify a stale file without repairing it or touching the indexes.

        Parameters
        ----------
        checkout : Path
            Consistent candidate release tree.
        name : str
            Manifest to corrupt.
        """
        render_records(checkout, '9.3.0-rc.2', write=True)
        path = checkout / name
        path.write_bytes(path.read_bytes().replace(b'9.3.0', b'9.2.0'))
        before = {p: p.read_bytes() for p in checkout.rglob('*') if p.is_file()}
        with pytest.raises(ValueError) as caught:
            records(checkout)
        assert name in str(caught.value)
        assert '9.2.0' in str(caught.value)
        assert before == {p: p.read_bytes() for p in checkout.rglob('*') if p.is_file()}

    @pytest.mark.parametrize(
        ('cli', 'server', 'location'),
        [
            ('9.2.0', '9.3.0', 'model --version'),
            ('9.3.0', '9.2.0', 'model lsp initialize.serverInfo.version'),
        ],
    )
    def test_runtime_drift(
        self: Self,
        cli: str,
        server: str,
        location: str,
    ) -> None:
        """
        Attribute a stale public version to the client that reported it.

        Parameters
        ----------
        cli, server : str
            Simulated command and initialization versions.
        location : str
            Expected diagnostic source.
        """
        reply = b'{"result":{"serverInfo":{"version":"' + server.encode() + b'"}}}'
        frame = f'Content-Length: {len(reply)}\r\n\r\n'.encode() + reply
        with (
            patch('subprocess.check_output', side_effect=[f'MODEL {cli}', frame]),
            pytest.raises(ValueError) as caught,
        ):
            verify_runtime(ROOT, '9.3.0')
        assert location in str(caught.value)
        assert '9.2.0' in str(caught.value)

    def test_successive_releases(
        self: Self,
        checkout: Path,
    ) -> None:
        """
        Keep candidate annotations when adding a stable release.

        Parameters
        ----------
        checkout : Path
            Disposable release tree.
        """
        render_records(checkout, '9.3.0-rc.2', write=True)
        archive = checkout / ARCHIVE
        link = b'[changes for v9.3.0-rc.2].\n'
        annotated = link + b'  - Keep this candidate annotation.\n'
        archive.write_bytes(archive.read_bytes().replace(link, annotated))
        candidate = archive.with_name('v9.3.0-rc.2.md').read_bytes()
        archive.with_name('v9.3.0.md').write_bytes(
            candidate.replace(b'v9.3.0-rc.2', b'v9.3.0')
            .replace(b'2030-02-03', b'2030-02-04')
            .replace(b'Improve\nnavigation.', b'Improve search.'),
        )

        render_records(checkout, '9.3.0', write=True)
        render_records(checkout, '9.3.0', check=True)
        body = archive.read_bytes()
        assert annotated in body
        assert body.index(b'- [MODEL v9.3.0]') < body.index(b'- [MODEL v9.3.0-rc.2]')

    def test_sync(
        self: Self,
        checkout: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Preserve history and pending edits across preview and repeated writes.

        Parameters
        ----------
        checkout : Path
            Prepared documentation tree.
        monkeypatch : pytest.MonkeyPatch
            Redirect CLI input and working directory.
        capsys : pytest.CaptureFixture
            Capture the displayed diff.
        """
        monkeypatch.chdir(checkout)
        args = ['release_policy.py', 'sync-records']
        monkeypatch.setattr('sys.argv', args)
        changelog = Path(CHANGELOG)
        changelog.write_bytes(
            changelog.read_bytes().replace(
                b'## Unreleased\n',
                b'## Unreleased\n\nPending work.\n',
            ),
        )
        before = {p: p.read_bytes() for p in Path().rglob('*.md')}
        main()
        preview = capsys.readouterr().out
        assert all(p.read_bytes() == original for p, original in before.items())
        assert 'Pending hosted checks' not in preview
        assert 'published' not in '\n'.join(
            s for s in preview.splitlines() if s.startswith('+')
        )
        with pytest.raises(ValueError, match='latest delivered milestone'):
            records(checkout)
        args.append('--write')
        main()
        assert capsys.readouterr().out == preview
        for path, original in before.items():
            if path.as_posix() in (ARCHIVE, README, ROADMAP, CHANGELOG):
                assert b'Improve navigation.  Add links.' in path.read_bytes()
                assert b'v9.3.0-rc.2.md' in path.read_bytes()
            else:
                assert path.read_bytes() == original
        assert b'Pending work.' in changelog.read_bytes()
        history = before[changelog].split(b'[MIT License]:')[0]
        historical = history[history.index(b'## [') :]
        assert historical in changelog.read_bytes()
        assert b'#930-rc2---2030-02-03' in changelog.read_bytes()
        assert b'release-9.3.0--rc.2-blue' in Path(README).read_bytes()
        assert records(checkout, tag='v9.3.0-rc.2') == '9.3.0-rc.2'
        with pytest.raises(ValueError, match='Git tag.*v9.3.0-rc.2'):
            records(checkout, tag='v9.3.0')
        with pytest.raises(ValueError, match='release/9.2.0'):
            records(checkout, branch='release/9.2.0')
        main()
        assert (
            capsys.readouterr().out.strip() == 'Release records already synchronized.'
        )


# !SECTION
