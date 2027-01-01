"""
:mod:`tests.unit.test_u_contracts` module.

Check the documented contract imports against SDK v1.
"""

from typing import Self

from modellang_core import contracts, v1
from modellang_core.sdk import contracts as sdk

# SECTION: TESTS


class TestPublicContracts:
    """Preserve public names and their canonical objects."""

    def test_exports(self: Self) -> None:
        """Keep every result and diagnostic identical across import paths."""
        assert contracts.__all__ == sdk.__all__
        for name in contracts.__all__:
            assert getattr(contracts, name) is getattr(sdk, name)
        assert contracts.SDKError is v1.SDKError


# !SECTION
