"""
:mod:`tests.unit.test_u_v1` module.

Test input selection in the public Python SDK.
"""

from typing import Any, Self

import pytest

from modellang_core.reasoning import SDKError
from modellang_core.v1 import check

# SECTION: TESTS


class TestSDKInput:
    """Exercise SDK input selection."""

    @pytest.mark.parametrize(
        ('params', 'message'),
        [
            pytest.param({}, 'exactly one', id='missing'),
            pytest.param(
                {'source': 'ontology: Demo', 'file': 'demo.model'},
                'exactly one',
                id='both',
            ),
            pytest.param({'file': ''}, 'nonempty path', id='empty-path'),
            pytest.param(
                {'source': b'bytes'},
                'must be a string',
                id='binary-source',
            ),
        ],
    )
    def test_invalid_input(
        self: Self,
        params: dict[str, Any],
        message: str,
    ) -> None:
        """
        Require exactly one valid source for a validation request.

        Parameters
        ----------
        params : dict
            Invalid arguments supplied by a dynamic SDK caller.
        message : str
            Diagnostic identifying the input violation.
        """
        with pytest.raises(SDKError, match=message) as failure:
            check(**params)
        assert failure.value.code == 'INVALID_PARAMS'


# !SECTION
