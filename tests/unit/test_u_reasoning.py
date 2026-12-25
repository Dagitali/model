"""
:mod:`tests.unit.test_u_reasoning` module.

Test structured errors shared by reasoning clients.
"""

from typing import Self

from modellang_core.reasoning import SDKError

# SECTION: TESTS


class TestReasoningErrors:
    """Exercise reasoning errors."""

    def test_structured_details(self: Self) -> None:
        """Keep diagnostic details separate from the human-readable message."""
        error = SDKError('INVALID_PARAMS', 'missing engine', field='engine')
        assert error.code == 'INVALID_PARAMS'
        assert str(error) == 'missing engine'
        assert error.details == {'field': 'engine'}


# !SECTION
