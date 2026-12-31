"""
:mod:`tests.unit.interop.test_u_vocabularies` module.

Check vocabulary normalization without invoking the MODEL compiler.
"""

from typing import Self

import pytest
import rdflib
from rdflib import OWL, RDF, RDFS, SKOS, Graph, Literal, Namespace, URIRef
from rdflib.namespace import SH

from modellang_core.interop.vocabularies import M, add_signature, normalize

# SECTION: CONSTANTS


EX = Namespace('urn:example:')


# !SECTION


# SECTION: TESTS


class TestVocabularies:
    """Translate scoped constraints and vocabulary declarations."""

    def test_annotations(self: Self) -> None:
        """Collect all projected annotations without mutating the input."""
        graph = Graph()
        graph.add((EX.Term, SKOS.hiddenLabel, Literal('old')))
        graph.add((EX.Term, RDFS.comment, Literal('note')))
        graph.add((EX.Term, OWL.versionInfo, Literal('1')))
        losses: list[str] = []
        assert not normalize(graph, losses)
        assert len(graph) == len(losses) == 3
        assert losses == sorted(losses)

    def test_legacy_bounds(self: Self) -> None:
        """Keep the old bounds and the SHACL projection consistent."""
        graph = Graph()
        add_signature(graph, EX.flag, EX.Item, rdflib.XSD.boolean, 0, 0)
        shape = graph.value(predicate=SH.path, object=EX.flag)
        assert graph.value(shape, SH.maxCount) == Literal(0)
        assert graph.value(shape, SH.datatype) == rdflib.XSD.boolean
        assert graph.value(EX.flag, M.maximum) == Literal(0)
        assert (EX.flag, RDF.type, OWL.DatatypeProperty) in normalize(graph, None)

    @pytest.mark.parametrize('predicate', [SKOS.broader, SKOS.narrower, SKOS.related])
    def test_links(
        self: Self,
        predicate: URIRef,
    ) -> None:
        """
        Keep the asserted direction without inferring subclass edges.

        Parameters
        ----------
        predicate : URIRef
            SKOS relation being normalized.
        """
        graph = Graph()
        graph.add((EX.A, predicate, EX.B))
        result = normalize(graph, None)
        assert (EX.A, predicate, EX.B) in result
        assert (EX.B, predicate, EX.A) not in result
        assert (EX.A, RDF.type, SKOS.Concept) in result
        assert (None, RDFS.subClassOf, None) not in result

    def test_relation_shape(self: Self) -> None:
        """Supply an object property signature using only a property shape."""
        graph = Graph()
        graph.add((EX.Shape, RDF.type, SH.PropertyShape))
        graph.add((EX.Shape, SH.targetClass, EX.Author))
        graph.add((EX.Shape, SH.path, EX.wrote))
        graph.add((EX.Shape, SH['class'], EX.Book))
        graph.add((EX.Shape, SH.minCount, Literal(1)))
        result = normalize(graph, None)
        assert (EX.wrote, RDF.type, OWL.ObjectProperty) in result
        assert (EX.wrote, RDFS.domain, EX.Author) in result
        assert (EX.wrote, RDFS.range, EX.Book) in result
        assert (EX.wrote, M.minimum, Literal(1)) in result


# !SECTION
