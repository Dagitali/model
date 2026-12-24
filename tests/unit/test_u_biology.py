"""
:mod:`tests.unit.test_u_biology` module.

Test polarity in anatomical relationship descriptions.
"""

from typing import Self

from modellang_core.biology import sentence

# SECTION: TESTS


class TestBiologicalPredicates:
    """Exercise biological predicates."""

    def test_negative_part(self: Self) -> None:
        """Negate a part relationship without reversing its direction."""
        assert (
            sentence('StdBiology.part_of', 'Cell', 'Wall', negative=True)
            == 'Cell is not part of Wall'
        )


# !SECTION
