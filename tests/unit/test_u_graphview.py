"""
:mod:`tests.unit.test_u_graphview` module.

Test semantic graph comparison for equivalent properties.
"""

from typing import Self

from rdflib import Graph, URIRef
from rdflib.namespace import OWL

from modellang_core.graphview import diff

# SECTION: TESTS


class TestGraphComparison:
    """Exercise graph comparison."""

    def test_equivalent_property(self: Self) -> None:
        """Treat equivalent property declarations as symmetric."""
        a, b = URIRef('urn:a'), URIRef('urn:b')
        left = Graph().add((a, OWL.equivalentProperty, b))
        right = Graph().add((b, OWL.equivalentProperty, a))
        result = diff(left, right)
        assert result['equivalent']
        assert not result['added'] and not result['removed']


# !SECTION
