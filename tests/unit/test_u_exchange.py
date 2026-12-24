"""
:mod:`tests.unit.test_u_exchange` module.

Test restrictions on external JSON-LD contexts.
"""

from typing import Self

import pytest

from modellang_core.exchange import read_graph

# SECTION: TESTS


class TestGraphImport:
    """Exercise graph import."""

    def test_reject_remote_context(self: Self) -> None:
        """Reject remote JSON-LD contexts before loading resources."""
        with pytest.raises(ValueError, match='remote JSON-LD contexts'):
            read_graph('{"@context":"https://example.org/schema"}', 'jsonld')


# !SECTION
