"""
:mod:`tests.unit.reasoning.test_u_execution` module.

Test structured errors shared by reasoning clients.
"""

from typing import Self
from unittest.mock import patch

from modellang_core.reasoning.execution import SDKError, execute
from modellang_core.reasoning.routing import Request
from tests import EXAMPLES

# SECTION: TESTS


class TestReasoningErrors:
    """Exercise reasoning errors."""

    def test_modal_timeout(self: Self) -> None:
        """Preserve uncertainty when evaluation cannot finish."""
        source = (EXAMPLES / 'reasoning.model').read_text(encoding='utf8')
        with patch(
            'modellang_core.logic.modal.query',
            return_value={'status': 'UNKNOWN', 'reason': 'timeout'},
        ):
            result = execute(Request('prove', 'Sunny', 'modal'), source).export()
        assert result['status'] == 'UNKNOWN'
        assert result['evidence'] == [{'reason': 'timeout'}]

    def test_structured_details(self: Self) -> None:
        """Keep diagnostic details separate from the human-readable message."""
        error = SDKError('INVALID_PARAMS', 'missing engine', field='engine')
        assert error.code == 'INVALID_PARAMS'
        assert str(error) == 'missing engine'
        assert error.details == {'field': 'engine'}


# !SECTION
