"""
:mod:`tests.unit.distribution.test_u_storage` module.

Check stable lock bytes, storage paths, and invalid package metadata.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.distribution import packages, storage
from modellang_core.distribution.packages import (
    FORMAT,
    encoded,
    folder,
    read_lock,
    safe,
    write,
)

# SECTION: TESTS


class TestPackageStorage:
    """Preserve the on-disk project layout across storage changes."""

    def test_encoding(self: Self) -> None:
        """Keep sorted keys, UTF-8 text, and the final newline."""
        assert encoded({'z': 'π', 'a': 1}) == '{\n  "a": 1,\n  "z": "π"\n}\n'.encode()

    def test_imports(self: Self) -> None:
        """Keep the original names bound to the storage implementation."""
        for name in ('FORMAT', 'encoded', 'folder', 'read_lock', 'safe', 'write'):
            assert getattr(packages, name) is getattr(storage, name)

    @pytest.mark.parametrize(
        'contents',
        [b'[]', b'{}', b'{"format":"MODEL-packages/1","packages":[]}'],
    )
    def test_invalid_lock(
        self: Self,
        tmp_path: Path,
        contents: bytes,
    ) -> None:
        """
        Reject invalid lock structures before looking up dependencies.

        Parameters
        ----------
        tmp_path : Path
            Isolated package root.
        contents : bytes
            JSON with a missing or malformed lock field.
        """
        write(tmp_path, 'model.lock', contents)
        with pytest.raises(ValueError, match=r'^invalid model\.lock$'):
            read_lock(tmp_path)

    @pytest.mark.parametrize(
        ('field', 'value', 'message'),
        [
            ('commit', 'main', 'invalid lock record'),
            ('sha256', 'abc', 'bad package hash'),
        ],
    )
    def test_invalid_record(
        self: Self,
        tmp_path: Path,
        field: str,
        value: str,
        message: str,
    ) -> None:
        """
        Reject an invalid field before loading any referenced package.

        Parameters
        ----------
        tmp_path : Path
            Isolated package root.
        field : str
            Field to replace in the lock record.
        value : str
            Invalid replacement value.
        message : str
            Expected validation diagnostic.
        """
        record = {'commit': '', 'sha256': 'a' * 64}
        record[field] = value
        lock = {'format': FORMAT, 'packages': {'demo': record}}
        write(tmp_path, 'model.lock', encoded(lock))
        with pytest.raises(ValueError, match=message):
            read_lock(tmp_path)

    def test_snapshot(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Replace a stored source and read its matching lock record.

        Parameters
        ----------
        tmp_path : Path
            Isolated project root.
        """
        digest = 'a' * 64
        relative = folder(digest) + '/src/main.model'
        assert relative == f'.model/packages/{digest}/src/main.model'
        write(tmp_path, relative, b'first')
        write(tmp_path, relative, b'second')
        assert safe(tmp_path, relative).read_bytes() == b'second'
        record = {'commit': 'b' * 40, 'sha256': digest}
        lock = {'format': 'MODEL-packages/1', 'packages': {'demo': record}}
        write(tmp_path, 'model.lock', encoded(lock))
        assert read_lock(tmp_path) == lock


# !SECTION
