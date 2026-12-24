"""
:mod:`tests.unit.test_u_exchange` module.

Test graph decoding, identifier recovery and RDF profile validation.
"""

from collections.abc import Callable
from typing import Self

import pytest
from rdflib import Graph

from modellang_core import exchange
from tests.support.subtests import SubtestSuite

# SECTION: CONSTANTS


read_graph: Callable[[str, str], Graph] = exchange.read_graph
restore: Callable[[Graph], str] = exchange.restore
PREFIXES = """@prefix e: <https://example.org/#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix m: <urn:model:metadata:> .
"""
ATTRIBUTE = 'e:p a owl:DatatypeProperty; rdfs:domain e:A; rdfs:range '
BOOLEAN = ATTRIBUTE + '<http://www.w3.org/2001/XMLSchema#boolean>'


# !SECTION


# SECTION: TESTS


class TestGraphImport(SubtestSuite):
    """Exercise graph import without consulting remote resources."""

    def test_formats(self: Self) -> None:
        """Reject malformed Turtle, XML declarations and nested JSON-LD."""
        for fmt, text, reason in [
            ('xml', '<!DOCTYPE rdf>', 'entities and doctypes'),
            ('rdf', '<!ENTITY example>', 'entities and doctypes'),
            ('jsonld', '{"@context":"https://example.org/"}', 'remote JSON-LD'),
            ('json-ld', '[{"@context":{"@import":"urn:local"}}]', 'remote JSON-LD'),
            ('jsonld', '[{"@graph":[]}]', 'single expanded'),
            ('jsonld', '{"@included":[]}', 'single expanded'),
            ('ttl', 'not Turtle', 'invalid ttl graph'),
        ]:
            with (
                self.subtests.test(fmt=fmt, text=text),
                pytest.raises(ValueError, match=reason),
            ):
                read_graph(text, fmt)

    def test_toon(self: Self) -> None:
        """Check table structure, term metadata and triple references."""
        header = 'terms[1]{kind,value,datatype,language}:\n'
        terms = header + '  "literal","text","",""\n'
        triples = terms + 'triples[1]{s,p,o}:\n'
        for text, reason in [
            ('', 'invalid TOON table terms'),
            (header, 'missing TOON row'),
            (header + '  "unknown","x","",""', 'invalid TOON term'),
            (header + '  "blank","","",""', 'invalid TOON term metadata'),
            (header + '  "literal","x","urn:type","en"', 'invalid TOON term metadata'),
            (triples + '  0,1,2', 'invalid TOON term reference'),
            (triples + '  0,true,0', 'invalid TOON term reference'),
            (triples + '  0,0,0', 'invalid RDF triple'),
            (terms + 'triples[0]{s,p,o}:\nextra', 'extra TOON data'),
        ]:
            with self.subtests.test(text=text), pytest.raises(ValueError, match=reason):
                read_graph(text, 'toon')

    def test_identifiers(self: Self) -> None:
        """Keep numeric and colliding URI suffixes distinct on import."""
        source = restore(read_graph('<urn:1> a <urn:A>. <urn:b:1> a <urn:A>.', 'ttl'))
        assert 'N1: <urn:1>' in source
        assert 'N1_2: <urn:b:1>' in source

    @pytest.mark.parametrize(
        ('statement', 'reason'),
        [
            ('e:A a owl:Ontology. e:B a owl:Ontology.', 'multiple ontologies'),
            ('e:A a owl:Thing.', 'unsupported type'),
            ('<relative> a owl:Class.', 'absolute RDF identifier'),
            ('e:A a owl:Class; m:identifier "A", "B".', 'expected one'),
            ('e:A a owl:Class; rdfs:label " pad ".', 'unsupported literal'),
            ('e:A a owl:Class; rdfs:label "a|b".', 'invalid preferred label'),
            ('e:p a owl:ObjectProperty.', 'undeclared term'),
            (ATTRIBUTE + 'e:Custom.', 'unsupported datatype'),
            (BOOLEAN + '; m:minimum "-1".', 'invalid bounds'),
            (BOOLEAN + '. e:x e:p "true".', 'invalid typed value'),
            ('e:A a owl:Class; owl:equivalentProperty e:B.', 'unknown property'),
            ('e:A a owl:Class; e:extra e:B.', 'unsupported RDF statements'),
            ('e:A a owl:Class. e:x a rdf:Statement.', 'unasserted evidence'),
        ],
    )
    def test_unsupported_statements(
        self: Self,
        statement: str,
        reason: str,
    ) -> None:
        """
        Reject graphs that cannot be represented faithfully in MODEL.

        Parameters
        ----------
        statement, reason : str
            Turtle statements and the expected import diagnostic.
        """
        graph = read_graph(PREFIXES + statement, 'ttl')
        with pytest.raises(ValueError, match=reason):
            restore(graph)


# !SECTION
