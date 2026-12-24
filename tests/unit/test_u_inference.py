"""
:mod:`tests.unit.test_u_inference` module.

Test proof initialization during incremental inference.
"""

from typing import Self

from modellang_core.inference import extend

# SECTION: TESTS


class TestIncrementalInference:
    """Exercise incremental inference."""

    def test_initial_fact(self: Self) -> None:
        """Keep a single asserted fact as the only proof row."""
        atom = ('isa', 'Tile', 'Square')
        proof, processed = extend({atom: 'given'}, [])
        assert proof == {atom: ('given', ())}
        assert processed == 1


# !SECTION
