"""
:mod:`tests.unit.test_u_client_requests` module.

Check input provenance and error translation at client boundaries.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core import v1
from modellang_core.client_requests import resolve_input, sdk_errors
from modellang_core.language.diagnostics import SourceError

# SECTION: TESTS


class TestClientRequests:
    """Preserve source data and transport-independent diagnostics."""

    def test_import_error(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Preserve imported source coordinates when converting exceptions.

        Parameters
        ----------
        tmp_path : Path
            Project root for the entry file and imported dependency.

        Raises
        ------
        SourceError
            Simulated dependency failure caught by the request handler.
        """
        dependency = tmp_path / 'shapes.model'
        original = SourceError(dependency, 'ontology: T\n  bad', 'line 2: invalid')
        with (
            pytest.raises(v1.SDKError) as failure,
            sdk_errors('ontology: Root', tmp_path / 'root.model'),
        ):
            raise original
        assert failure.value.__cause__ is original
        assert failure.value.as_dict() == {
            'code': 'MODEL_ERROR',
            'message': 'line 2: invalid',
            'path': str(dependency),
            'line': 2,
            'column': 3,
        }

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

    def test_sdk_error(self: Self) -> None:
        """
        Pass through client failures without replacing their details.

        Raises
        ------
        SDKError
            Simulated client error captured by the assertion.
        """
        original = v1.SDKError('INVALID_PARAMS', 'bad expression', field='goal')
        with pytest.raises(v1.SDKError) as failure, sdk_errors('', None):
            raise original
        assert failure.value is original


# !SECTION
