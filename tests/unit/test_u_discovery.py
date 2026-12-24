"""
:mod:`tests.unit.test_u_discovery` module.

Test validation of conjecture generation options.
"""

from typing import Self

import pytest

from modellang_core.discovery import choices
from modellang_core.syntax import Node

# SECTION: TESTS


class TestDiscoveryChoices:
    """Exercise discovery choices."""

    def test_duplicate_choice(self: Self) -> None:
        """Reject repeated discovery options at their source."""
        node = Node(1, 'choices:', [Node(2, '- first'), Node(3, '- first')])
        with pytest.raises(ValueError, match='distinct choices'):
            choices(node, {'first', 'second'})


# !SECTION
