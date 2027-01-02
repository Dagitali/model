"""
:mod:`tests.unit.interop.test_u_graphview` module.

Test semantic graph comparison for equivalent properties.
"""

from collections.abc import Callable
from typing import Self

import pytest
from rdflib import OWL, RDF, RDFS, BNode, Graph, URIRef

from modellang_core.interop import graphview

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

    def test_incomplete_restriction(self: Self) -> None:
        """Reject a value restriction without a property."""
        graph = Graph()
        graph.add((URIRef('urn:Class'), RDFS.subClassOf, BNode()))
        with pytest.raises(ValueError, match='missing .*onProperty'):
            graphview.diff(graph, Graph())

    def test_incomplete_statement(self: Self) -> None:
        """Reject provenance without a subject before rendering a triple."""
        graph = Graph()
        graph.add((BNode(), RDF.type, RDF.Statement))
        with pytest.raises(ValueError, match='missing .*subject'):
            graphview.diff(graph, Graph())


# !SECTION
