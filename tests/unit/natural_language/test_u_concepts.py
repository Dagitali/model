"""
:mod:`tests.unit.natural_language.test_u_concepts` module.

Test concept English grammar and conflicting declarations.
"""

from typing import Self

import pytest

from modellang_core.natural_language.concepts import encode
from tests.support import InvalidInputSuite

# SECTION: TESTS


class TestConceptEncoding:
    """Exercise concept encoding."""

    parent = 'Every square is a rectangle.'

    def test_duplicate_parent(self: Self) -> None:
        """Declaring the same parent twice leaves the hierarchy unchanged."""
        assert encode(f'{self.parent} {self.parent}') == encode(self.parent)

    def test_invalid_ontology_name(self: Self) -> None:
        """Reject an invalid name before translating a passage."""
        with pytest.raises(ValueError, match='invalid ontology name'):
            encode(self.parent, name='two words')


@InvalidInputSuite.cases(
    [
        ('Every square is a rectangle', 'ending with a period'),
        ('Maybe every square is a rectangle.', 'unsupported concept sentence'),
        ('Every square glows.', 'unsupported class sentence'),
        (
            'Every square has sides 4. Every square has sides 5.',
            'conflicting where values',
        ),
        (
            'Relation part_of links A to B. Relation part_of links A to C.',
            'conflicting relation signature',
        ),
    ],
)
class TestInvalidConcepts(InvalidInputSuite):
    """Reject malformed sentences and contradictory declarations."""

    parse_input = staticmethod(encode)


# !SECTION
