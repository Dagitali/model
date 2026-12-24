"""
:mod:`tests.unit.test_u_spatial` module.

Test self-containment cycles in spatial reasoning.
"""

from types import SimpleNamespace
from typing import Self

import pytest

from modellang_core.spatial import check

# SECTION: TESTS


class TestSpatialConsistency:
    """Exercise spatial consistency."""

    def test_self_containment(self: Self) -> None:
        """Reject a region inside itself."""
        facts = SimpleNamespace(schema={'spatial': ['Geo.inside']})
        with pytest.raises(ValueError, match='spatial cycle'):
            check(facts, {('Geo.inside', 'A', 'A')})


# !SECTION
