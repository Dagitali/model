"""
:mod:`tests.unit.math.test_u_causal` module.

Test intervention semantics for binary causal graphs.
"""

from typing import Self

from modellang_core.math.causal import worlds

# SECTION: TESTS


class TestCausalWorlds:
    """Exercise causal worlds."""

    def test_fixed_outcome(self: Self) -> None:
        """Keep an intervened variable fixed across possible worlds."""
        graph = {'order': ['Rain'], 'variables': {'Rain': {'parents': []}}}
        assert list(
            worlds(graph, {'Rain': True}),  # type: ignore[no-untyped-call]
        ) == [({'Rain': True}, 1)]


# !SECTION
