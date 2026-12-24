"""
:mod:`tests.unit.test_u_certificates` module.

Test validation of exported proof certificates.
"""

from typing import Self

import pytest

from modellang_core.certificates import pack

# SECTION: TESTS


class TestCertificatePacking:
    """Exercise certificate packing."""

    def test_invalid_payload(self: Self) -> None:
        """Validate the payload before returning a certificate."""
        with pytest.raises(ValueError):
            pack({})  # type: ignore[no-untyped-call]


# !SECTION
