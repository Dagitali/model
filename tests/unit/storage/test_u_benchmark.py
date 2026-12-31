"""
:mod:`tests.unit.storage.test_u_benchmark` module.

Test the chain generator used by the database benchmark.
"""

from typing import Self

from modellang_core.storage.benchmark import chain

# SECTION: TESTS


class TestBenchmarkChain:
    """Exercise benchmark chains."""

    def test_adjacent_edges(self: Self) -> None:
        """Generate only consecutive links for a three-node chain."""
        edges = [
            line.strip()
            for line in chain(3).splitlines()  # type: ignore[no-untyped-call]
            if line.strip().startswith('- ')
        ]
        assert edges == ['- N0 edge N1', '- N1 edge N2']


# !SECTION
