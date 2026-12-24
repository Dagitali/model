"""
:mod:`tests.unit.test_u_kernel` module.

Test standalone proof envelope validation.
"""

from typing import Self

import pytest

from modellang_core.kernel import replay

# SECTION: TESTS


class TestProofKernel:
    """Exercise proof kernel."""

    def test_invalid_envelope(self: Self) -> None:
        """Reject incomplete certificates before replaying proof rows."""
        with pytest.raises(ValueError):
            replay({'format': 'MODEL-Horn/1'})


# !SECTION
