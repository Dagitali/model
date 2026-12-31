"""
:mod:`tests.unit.verification.test_u_init` module.

Check proof verification contracts.
"""

from typing import Self

from modellang_core import verification

# SECTION: TESTS


class TestVerification:
    """Keep the package namespace independent of individual clients."""

    def test_namespace(self: Self) -> None:
        """Load implementation functions only from their owning modules."""
        assert {'dispatch', 'certificate', 'derive', 'output'}.isdisjoint(
            vars(verification),
        )


# !SECTION
