"""
:mod:`tests.unit.test_u_protocol` module.

Test ambiguous keys in SDK request objects.
"""

from typing import Self

import pytest

from modellang_core.protocol import _object

# SECTION: TESTS


class TestSDKProtocol:
    """Exercise the SDK protocol."""

    def test_duplicate_key(self: Self) -> None:
        """Reject duplicate object keys instead of overwriting values."""
        with pytest.raises(ValueError, match='duplicate key'):
            _object([('method', 'ask'), ('method', 'check')])


# !SECTION
