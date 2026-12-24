"""
:mod:`tests.unit.test_u_concept_language` module.

Test ontology names in the concept language encoder.
"""

from typing import Self

import pytest

from modellang_core.concept_language import encode

# SECTION: TESTS


class TestConceptEncoding:
    """Exercise concept encoding."""

    def test_invalid_ontology_name(self: Self) -> None:
        """Reject an invalid name before translating a passage."""
        with pytest.raises(ValueError, match='invalid ontology name'):
            encode('Every square is a rectangle.', name='two words')


# !SECTION
