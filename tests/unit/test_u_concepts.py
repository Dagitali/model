"""
:mod:`tests.unit.test_u_concepts` module.

Test plain-language descriptions of qualified relationships.
"""

from collections.abc import Callable
from typing import Self

from modellang_core import concepts
from modellang_core.logic.horn import Atom

# SECTION: TESTS


class TestConceptDescriptions:
    """Exercise concept descriptions."""

    def test_qualified_relation(self: Self) -> None:
        """Render a namespaced dependency in subject order."""
        describe: Callable[[Atom], str] = concepts.describe
        assert describe(('Lib.depends_on', 'Task', 'Input')) == 'Task depends on Input'


# !SECTION
