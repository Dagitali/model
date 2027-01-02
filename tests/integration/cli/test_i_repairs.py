"""
:mod:`tests.integration.cli.test_i_repairs` module.

Exercise preview, review, and guarded writes against real files.
"""

from pathlib import Path
from typing import Self
from unittest.mock import patch

from tests.support.cli import cli_error, invoke_json

# SECTION: CONSTANTS

SOURCE = 'ontology: Demo\nversion: 1\nclasses:\n  - Mouse\ninstances:\n  Jerry: Moue\n'

# !SECTION


# SECTION: TESTS


class TestRepairs:
    """Bind explicit decisions to the original source bytes."""

    def test_choice(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Require qualification for two independent declarations.

        Parameters
        ----------
        tmp_path : Path
            Temporary project root.
        """
        for name in ('Biology', 'Spreadsheet'):
            (tmp_path / f'{name}.model').write_text(
                f'ontology: {name}\nversion: 1\nclasses:\n  - Cell\n',
                encoding='utf8',
            )
        path = tmp_path / 'entry.model'
        source = 'ontology: Main\nversion: 1\nimports:\n  bio: Biology.model\n  sheet: Spreadsheet.model\ninstances:\n  X: Cell\n'
        path.write_bytes(source.encode())
        plan = invoke_json(dict, 'fix', path, '--dry-run', '--json')
        (row,) = plan['diagnostics']
        assert row['review_policy'] == 'choice' and row['reason_code'] == 'E103'
        assert [e['replacement'] for e in row['candidates']] == [
            'bio.Cell',
            'sheet.Cell',
        ]
        assert 'choice' in cli_error('fix', path, '--safe')
        assert 'revision' in cli_error('fix', path, '--choice', 'bio.Cell')
        assert path.read_bytes() == source.encode()
        assert invoke_json(
            dict,
            'fix',
            path,
            '--choice',
            'bio.Cell',
            '--revision',
            plan['revision'],
            '--json',
        )['applied']
        assert path.read_bytes() == source.replace('X: Cell', 'X: bio.Cell').encode()

    def test_preview(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Preview a spelling correction and invalidate it after a change.

        Parameters
        ----------
        tmp_path : Path
            Temporary document directory.
        """
        path = tmp_path / 'mouse.model'
        path.write_bytes(SOURCE.encode())
        plan = invoke_json(
            dict,
            'fix',
            path,
            '--choice',
            'Mouse',
            '--dry-run',
            '--json',
        )
        assert not plan['applied'] and '+  Jerry: Mouse' in plan['diff']
        assert invoke_json(dict, 'fix', path, '--dry-run', '--json') == plan
        assert path.read_bytes() == SOURCE.encode()
        path.write_bytes(SOURCE.encode() + b'# later')
        assert 'stale' in cli_error(
            'fix',
            path,
            '--choice',
            'Mouse',
            '--revision',
            plan['revision'],
        )
        assert path.read_bytes().endswith(b'# later')

    def test_safe(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Require successful validation and preserve CRLF bytes.

        Parameters
        ----------
        tmp_path : Path
            Temporary document directory.
        """
        path = tmp_path / 'entry.model'
        source = SOURCE.replace('Moue', 'Mouse').replace('\n', '  \r\n').encode()
        path.write_bytes(source)
        before = invoke_json(dict, 'fix', path, '--safe', '--dry-run', '--json')
        assert not before['applied'] and before['diff']
        assert path.read_bytes() == source
        with patch(
            'modellang_core.language.repairs.dump_ir',
            side_effect=['first', 'second'],
        ):
            assert 'meaning' in cli_error('fix', path, '--safe')
        assert path.read_bytes() == source
        assert invoke_json(dict, 'fix', path, '--safe', '--json')['applied']
        assert path.read_bytes() == source.replace(b'  \r\n', b'\r\n')
        assert not invoke_json(dict, 'fix', path, '--safe', '--json')['applied']


# !SECTION
