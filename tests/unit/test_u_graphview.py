"""
:mod:`tests.unit.test_u_graphview` module.

Test semantic graph comparison for equivalent properties.
"""

from collections.abc import Callable
from typing import Self

from rdflib import OWL, RDF, Graph, URIRef

from modellang_core import graphview

# SECTION: TESTS


class TestGraphComparison:
    """Exercise graph comparison."""

    def test_equivalent_property(self: Self) -> None:
        """Propagate facts across symmetric and transitive property links."""
        diff: Callable[[Graph, Graph], dict[str, object]] = graphview.diff
        a, b, c = (URIRef(f'urn:{name}') for name in 'abc')
        left, right = Graph(), Graph()
        for prop in (a, b, c):
            for graph in (left, right):
                graph.add((prop, RDF.type, OWL.ObjectProperty))
        for first, second in ((a, b), (b, c)):
            left.add((first, OWL.equivalentProperty, second))
            right.add((second, OWL.equivalentProperty, first))
        right.add((c, OWL.equivalentProperty, a))
        subject, target = URIRef('urn:x'), URIRef('urn:y')
        left.add((subject, a, target))
        assert not diff(left, right)['equivalent']
        right.add((subject, c, target))
        result = diff(left, right)
        assert result['equivalent']
        assert not result['added'] and not result['removed']


# !SECTION
