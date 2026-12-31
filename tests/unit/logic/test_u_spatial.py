"""
:mod:`tests.unit.logic.test_u_spatial` module.

Test self-containment cycles in spatial reasoning.
"""

from collections.abc import Callable
from types import SimpleNamespace
from typing import Self

import pytest

from modellang_core.logic import spatial
from modellang_core.logic.horn import Atom

# SECTION: TESTS


class TestSpatialConsistency:
    """Exercise spatial consistency."""

    def test_self_containment(self: Self) -> None:
        """Reject a region inside itself."""
        check: Callable[[SimpleNamespace, set[Atom]], None] = spatial.check
        facts = SimpleNamespace(schema={'spatial': ['Geo.inside']})
        with pytest.raises(ValueError, match='spatial cycle'):
            check(facts, {('Geo.inside', 'A', 'A')})


# !SECTION
