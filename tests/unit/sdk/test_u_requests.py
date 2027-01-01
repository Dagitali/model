"""
:mod:`tests.unit.sdk.test_u_requests` module.

Check input provenance and error translation at client boundaries.
"""

from pathlib import Path
from typing import Self

from modellang_core.sdk.requests import resolve_input

# SECTION: TESTS


class TestClientRequests:
    """Preserve source data and transport-independent diagnostics."""

    def test_input(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Decode a UTF-8 file with Windows line endings and a Unicode name.

        Parameters
        ----------
        tmp_path : Path
            Temporary source directory.
        """
        path = tmp_path / 'square π.model'
        path.write_bytes('ontology: T\r\n# π\r\n'.encode())
        assert resolve_input(None, path) == ('ontology: T\n# π\n', path.resolve())
        assert resolve_input('', None) == ('', None)


# !SECTION
