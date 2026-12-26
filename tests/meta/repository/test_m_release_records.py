"""
:mod:`tests.meta.repository.test_m_release_records` module.

Exercise release record preparation in a disposable documentation tree.
"""

import shutil
from pathlib import Path
from typing import Self

import pytest

from tools.release_policy import main, records
from tools.release_records import (
    ARCHIVE,
    CHANGELOG,
    README,
    ROADMAP,
    render_records,
)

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
    shutil.copytree(ROOT / 'docs/releases', tmp_path / 'docs/releases')
    for name in (CHANGELOG, README, ROADMAP, 'RELEASE.md'):
        shutil.copyfile(ROOT / name, tmp_path / name)
    (tmp_path / 'pyproject.toml').write_text('[project]\nversion = "9.3.0rc2"\n')
    (tmp_path / 'docs/releases/v9.3.0-rc.2.md').write_text(
        '# MODEL v9.3.0-rc.2\n\n2030-02-03 — Improve navigation.\n\n'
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
            (CHANGELOG, '## [0.1.3] - 2026-12-26', 'Duplicate version'),
            (ARCHIVE, '- [MODEL v0.1.3] — 2026-12-26.', 'Duplicate version'),
            (ROADMAP, '| 0.1.3 | Duplicate | Example |', 'Duplicate version'),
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
        line: str,
        error: str,
    ) -> None:
        """
        Reject conflicting records before changing any output.

        Parameters
        ----------
        checkout : Path
            Prepared documentation tree.
        name, line : str
            File and conflicting text.
        error : str
            Expected diagnostic.
        """
        path = checkout / name
        path.write_bytes(line.encode() + b'\n' + path.read_bytes())
        before = {p: p.read_bytes() for p in checkout.rglob('*.md')}
        with pytest.raises(ValueError, match=error):
            render_records(checkout, '9.3.0-rc.2', write=True)
        assert all(p.read_bytes() == original for p, original in before.items())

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
        assert records(checkout) == '9.3.0-rc.2'
        main()
        assert (
            capsys.readouterr().out.strip() == 'Release records already synchronized.'
        )


# !SECTION
