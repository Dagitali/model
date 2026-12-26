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
    render_records,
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
        '# MODEL v9.3.0-rc.2\n\n2030-02-03 — Improve\nnavigation.\n\n'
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

    @pytest.mark.parametrize(
        ('name', 'line', 'error'),
        [
            (CHANGELOG, re.compile(r'- \[\\\[\d'), 'Duplicate version'),
            (CHANGELOG, re.compile(r'## \[\d'), 'Duplicate version'),
            (ARCHIVE, re.compile(r'- \[MODEL v\d'), 'Duplicate version'),
            (ROADMAP, re.compile(r'\| \d'), 'Duplicate version'),
            (CHANGELOG, '## [9.3.0-rc.2] - 2030-02-04', 'Conflicting date'),
            (ARCHIVE, '- [MODEL v9.3.0-rc.2] — 2030-02-04.', 'Conflicting date'),
            (README, '<!-- releases:summary -->', 'Invalid release markers'),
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

    @pytest.mark.parametrize(
        ('name', 'key'),
        [
            (CHANGELOG, 'contents'),
            (CHANGELOG, 'history'),
            (ARCHIVE, 'series'),
            (ARCHIVE, 'archive'),
            (README, 'summary'),
        ],
    )
    def test_lost_markers(
        self: Self,
        checkout: Path,
        name: str,
        key: str,
    ) -> None:
        """
        Detect removed delimiters even when visible Markdown is unchanged.

        Parameters
        ----------
        checkout : Path
            Disposable release tree.
        name, key : str
            Document and managed section to damage.
        """
        render_records(checkout, '9.3.0-rc.2', write=True)
        path = checkout / name
        text = path.read_bytes()
        for prefix in ('', '/'):
            text = text.replace(f'<!-- {prefix}releases:{key} -->'.encode(), b'')
        path.write_bytes(text)
        with pytest.raises(ValueError, match=f'Invalid release markers for {key}'):
            render_records(checkout, '9.3.0-rc.2', check=True)
        assert path.read_bytes() == text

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
                assert b'Improve navigation.' in path.read_bytes()
                assert b'v9.3.0-rc.2.md' in path.read_bytes()
            else:
                assert path.read_bytes() == original
        assert b'Pending work.' in changelog.read_bytes()
        historical = (
            before[changelog]
            .split(b'<!-- /releases:history -->')[1]
            .split(b'[MIT License]:')[0]
        )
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
