"""
:mod:`tests.unit.discovery.test_u_conjectures` module.

Test validation of conjecture generation options.
"""

from typing import Self

import pytest

from modellang_core.discovery.conjectures import choices
from modellang_core.language.source import Node

# SECTION: TESTS


class TestDiscoveryChoices:
    """Exercise discovery choices."""

    def test_choice_order(self: Self) -> None:
        """Preserve input order even when names are out of order."""
        node = Node(1, 'choices:', [Node(2, '- second'), Node(3, '- first')])
        assert choices(node, {'first', 'second'}) == ['second', 'first']

    @pytest.mark.parametrize(
        'items',
        [(), ('other',), ('first', 'first')],
        ids=['empty', 'unknown', 'duplicate'],
    )
    def test_invalid_choices(
        self: Self,
        items: tuple[str, ...],
    ) -> None:
        """
        Reject empty, unknown, or repeated discovery options at their source.

        Parameters
        ----------
        items : tuple
            Names in the discovery options block.
        """
        children = [Node(i, f'- {name}') for i, name in enumerate(items, 2)]
        with pytest.raises(
            ValueError,
            match='line 1: expected distinct choices from first, second',
        ):
            choices(Node(1, 'choices:', children), {'first', 'second'})


# !SECTION
