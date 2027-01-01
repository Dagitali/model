"""
:mod:`tests.unit.sdk.test_u_contracts` module.

Check the SDK consistency response and shared operation types.
"""

from typing import Self

from modellang_core.reasoning import results
from modellang_core.sdk import contracts

# SECTION: TESTS


class TestContracts:
    """Keep typed records synchronized with reasoning results."""

    def test_results(self: Self) -> None:
        """Keep the wire check fields required and reuse inference records."""
        assert contracts.CheckResult.__required_keys__ == {
            'ontology',
            'valid',
            'facts',
            'rules',
        }
        assert contracts.AskResult is results.AskResult
        assert contracts.InferResult is results.InferResult
        assert contracts.SelectResult is results.SelectResult
        assert contracts.Operation is results.Operation


# !SECTION
