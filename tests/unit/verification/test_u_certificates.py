"""
:mod:`tests.unit.verification.test_u_certificates` module.

Test validation of exported proof certificates.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.verification import certificates

# SECTION: TESTS


class TestCertificatePacking:
    """Exercise certificate packing."""

    def test_invalid_payload(self: Self) -> None:
        """Validate the payload before returning a certificate."""
        pack: Callable[[dict[str, object]], object] = certificates.pack
        with pytest.raises(ValueError, match='malformed certificate'):
            pack({})


# !SECTION
