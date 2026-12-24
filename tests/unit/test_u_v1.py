"""
:mod:`tests.unit.test_u_v1` module.

Test input selection in the public Python SDK.
"""

from typing import Self

import pytest

from modellang_core.reasoning import SDKError
from modellang_core.v1 import check

# SECTION: TESTS


class TestSDKInput:
    """Exercise SDK input selection."""

    def test_mutually_exclusive_sources(self: Self) -> None:
        """Require exactly one source for a validation request."""
        with pytest.raises(SDKError, match='exactly one') as failure:
            check('ontology: Demo', file='demo.model')
        assert failure.value.code == 'INVALID_PARAMS'


# !SECTION
