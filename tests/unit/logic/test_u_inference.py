"""
:mod:`tests.unit.logic.test_u_inference` module.

Test proof initialization during incremental inference.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.logic import inference
from modellang_core.logic.horn import Atom, Proof, Rule

# SECTION: TESTS


class TestIncrementalInference:
    """Exercise incremental inference."""

    def test_initial_fact(self: Self) -> None:
        """Keep a single asserted fact as the only proof row."""
        extend: Callable[[dict[Atom, str], list[Rule]], tuple[Proof, int]] = (
            inference.extend
        )
        atom = ('isa', 'Tile', 'Square')
        proof, processed = extend({atom: 'given'}, [])
        assert proof == {atom: ('given', ())}
        assert processed == 1


# !SECTION
