"""
:mod:`tests.unit.math.test_u_init` module.

Check the mathematical package alongside Python's math library.
"""

import math
from typing import Self

from modellang_core import math as model_math

# SECTION: TESTS


class TestMathPackage:
    """Keep the domain package distinct from the standard library."""

    def test_namespace(self: Self) -> None:
        """Use the standard square root alongside MODEL expressions."""
        assert math.sqrt(9) == 3
        assert model_math.__name__ == 'modellang_core.math'


# !SECTION
