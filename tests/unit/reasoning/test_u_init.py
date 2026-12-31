"""
:mod:`tests.unit.reasoning.test_u_init` module.

Check the SDK bindings to the shared inference services.
"""

from typing import Self

from modellang_core import v1
from modellang_core.reasoning import execution, routing

# SECTION: TESTS


class TestReasoning:
    """Keep the SDK on the same engine path as terminal clients."""

    def test_bindings(self: Self) -> None:
        """Route SDK requests through the common request and executor."""
        assert v1.Request is routing.Request
        assert v1.execute is execution.execute


# !SECTION
