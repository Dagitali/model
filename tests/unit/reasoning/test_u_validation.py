"""
:mod:`tests.unit.reasoning.test_u_validation` module.

Check input provenance and error translation at client boundaries.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.language.diagnostics import SourceError
from modellang_core.reasoning.validation import SDKError, model_errors

# SECTION: TESTS


class TestValidation:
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
            pytest.raises(SDKError) as failure,
            model_errors('ontology: Root', tmp_path / 'root.model'),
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

    def test_sdk_error(self: Self) -> None:
        """
        Pass through client failures without replacing their details.

        Raises
        ------
        SDKError
            Simulated client error captured by the assertion.
        """
        original = SDKError('INVALID_PARAMS', 'bad expression', field='goal')
        with pytest.raises(SDKError) as failure, model_errors('', None):
            raise original
        assert failure.value is original


# !SECTION
