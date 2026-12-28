"""
:mod:`tests.unit.logic.test_u_contexts` module.

Test inheritance cycles in local reasoning contexts.
"""

from typing import Self

import pytest

from modellang_core.logic.contexts import evaluate

# SECTION: TESTS


class TestContextInheritance:
    """Exercise context inheritance."""

    def test_parent_cycle(self: Self) -> None:
        """Stop when a context inherits from itself."""
        with pytest.raises(ValueError, match='cyclic context'):
            evaluate(
                {'Loop': {'parent': 'Loop'}},
            )  # type: ignore[no-untyped-call]


# !SECTION
