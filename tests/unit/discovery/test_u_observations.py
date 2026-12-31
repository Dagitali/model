"""
:mod:`tests.unit.discovery.test_u_observations` module.

Check exact empirical support.
"""

from typing import Any, Self

from modellang_core.discovery.observations import summarize
from modellang_core.logic.horn import Proof

# SECTION: TESTS


class TestObservations:
    """Keep fractional confidence exact."""

    def test_symmetry(self: Self) -> None:
        """Count a reciprocal pair and one unmatched edge."""
        row: dict[str, Any] = {'relation': 'edge', 'kind': 'symmetry'}
        base: Proof = {('edge', a, b): ('given', ()) for a, b in ('ab', 'ba', 'bc')}
        summarize(row, base, 'Graph')
        assert row['confidence'] == '2/3'
        assert row['status'] == 'PROPOSED'


# !SECTION
