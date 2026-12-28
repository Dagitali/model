"""
:mod:`tests.unit.test_u_lexical` module.

Check the shared grammar for unqualified identifiers.
"""

import re
from typing import Self

from modellang_core.lexical import ID

# SECTION: TESTS


class TestIdentifiers:
    """Distinguish identifiers from terms and qualified references."""

    def test_identifiers(self: Self) -> None:
        """Allow digits after the first character and preserve underscores."""
        assert all(re.fullmatch(ID, name) for name in ('x', '_', '_x2', 'X_1'))
        assert not any(re.fullmatch(ID, name) for name in ('', '2x', '?x', 'A.x'))


# !SECTION
