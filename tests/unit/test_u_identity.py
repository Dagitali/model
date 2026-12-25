"""
:mod:`tests.unit.test_u_identity` module.

Test validation of absolute resource identifiers.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import identity

# SECTION: TESTS


class TestResourceIdentity:
    """Exercise resource identity."""

    def test_invalid_uri(self: Self) -> None:
        """Reject malformed escapes and missing HTTP hosts."""
        uri: Callable[[str], str] = identity.uri
        with pytest.raises(ValueError, match='invalid absolute URI'):
            uri('urn:test%GG')
        with pytest.raises(ValueError, match='missing URI host'):
            uri('https:///item')


# !SECTION
