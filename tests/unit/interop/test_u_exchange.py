"""
:mod:`tests.unit.interop.test_u_exchange` module.

Test graph decoding, identifier recovery, and RDF profile validation.
"""

from collections.abc import Callable
from typing import Self

import pytest
from rdflib import Graph

from modellang_core.interop import exchange

# SECTION: CONSTANTS


read_graph: Callable[[str, str], Graph] = exchange.read_graph
restore: Callable[[Graph], str] = exchange.restore
PREFIXES = """@prefix e: <https://example.org/#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix m: <urn:model:metadata:> .
"""
ATTRIBUTE = 'e:p a owl:DatatypeProperty; rdfs:domain e:A; rdfs:range '
BOOLEAN = ATTRIBUTE + '<http://www.w3.org/2001/XMLSchema#boolean>'


# !SECTION


# SECTION: TESTS


class TestGraphImport:
    """Exercise graph import without consulting remote resources."""

    def test_toon_diagnostic(self: Self) -> None:
        """Preserve the exchange format prefix on TOON decoding failures."""
        with pytest.raises(
            ValueError,
            match='^invalid TOON: invalid TOON table terms$',
        ):
            read_graph('', 'toon')

    @pytest.mark.parametrize(
        ('rdf_format', 'source', 'diagnostic'),
        [
            ('xml', '<!DOCTYPE rdf>', 'entities and doctypes'),
            ('rdf', '<!ENTITY example>', 'entities and doctypes'),
            ('jsonld', '{"@context":"https://example.org/"}', 'remote JSON-LD'),
            ('json-ld', '[{"@context":{"@import":"urn:local"}}]', 'remote JSON-LD'),
            ('jsonld', '[{"@graph":[]}]', 'single expanded'),
            ('jsonld', '{"@included":[]}', 'single expanded'),
            (
                'jsonld',
                '{"@id":"urn:A","undefined":"lost"}',
                'unmapped JSON-LD property undefined',
            ),
            ('jsonld', '{"@context":{"block":"@graph"},"block":[]}', 'single expanded'),
            (
                'jsonld',
                '{"@context":{},"@graph":[{"@context":"https://example.org/"}]}',
                'remote JSON-LD',
            ),
            ('ttl', 'not Turtle', 'invalid ttl graph'),
        ],
        ids=(
            'doctype entity remote-context import graph included unmapped graph-alias nested-remote turtle '
        ).split(),
    )
    def test_invalid_serialization(
        self: Self,
        rdf_format: str,
        source: str,
        diagnostic: str,
    ) -> None:
        """
        Reject malformed Turtle, XML declarations, and nested JSON-LD.

        Parameters
        ----------
        rdf_format, source, diagnostic : str
            Decoder, invalid input, and expected diagnostic.
        """
        with pytest.raises(ValueError, match=diagnostic):
            read_graph(source, rdf_format)

    @pytest.mark.parametrize(
        ('statement', 'reason'),
        [
            ('e:A a owl:Class; rdfs:label 42.', 'unsupported label datatype'),
            ('e:A a skos:ConceptScheme.', 'unsupported type'),
            ('e:p a rdf:Property; rdfs:domain e:A.', 'domain and range'),
            (
                'e:p a rdf:Property; rdfs:domain e:A; rdfs:range xsd:date.',
                'unsupported datatype',
            ),
            (
                'e:p a owl:ObjectProperty; rdfs:domain e:A; rdfs:range xsd:boolean.',
                'conflicting object',
            ),
            ('e:s a sh:NodeShape; sh:targetClass e:A.', 'NodeShape requires'),
            ('e:s a sh:PropertyShape; sh:path [ sh:inversePath e:p ].', 'inversePath'),
            ('e:s a sh:PropertyShape; sh:path e:p.', 'simple IRI path'),
            (
                'e:s a sh:PropertyShape; sh:path e:p; sh:targetClass e:A; sh:class e:B; sh:datatype xsd:boolean.',
                'conflicting SHACL',
            ),
            (
                'e:s a sh:PropertyShape; sh:path e:p; sh:targetClass e:A; sh:class [].',
                'named SHACL class',
            ),
            (
                'e:s a sh:PropertyShape; sh:path e:p; sh:targetClass e:A; sh:datatype xsd:string.',
                'unsupported SHACL datatype',
            ),
            (
                'e:s a sh:PropertyShape; sh:path e:p; sh:targetClass e:A; sh:maxCount -1.',
                'invalid SHACL',
            ),
            (
                'e:s a sh:PropertyShape; sh:path e:p; sh:targetClass e:A; sh:maxCount 1. e:p m:maximum 2.',
                'expected one .*maximum',
            ),
            (
                'e:s a sh:PropertyShape; sh:path e:p; sh:targetClass e:A; sh:class e:B. e:p rdfs:domain e:C.',
                'expected one .*domain',
            ),
            (
                'e:A rdfs:subClassOf [ a owl:Restriction; owl:onProperty e:p; owl:someValuesFrom e:B ].',
                'someValuesFrom',
            ),
            ('e:A a owl:Ontology. e:B a owl:Ontology.', 'multiple ontologies'),
            ('<urn:x> <urn:p> <urn:y> .', 'expected distinct classes'),
            ('e:A a owl:Thing.', 'unsupported type'),
            ('<relative> a owl:Class.', 'absolute RDF identifier'),
            ('e:A a owl:Class; m:identifier "A", "B".', 'expected one'),
            ('e:A a owl:Class; rdfs:label " pad ".', 'unsupported literal'),
            ('e:A a owl:Class; rdfs:label e:B.', 'unsupported literal'),
            ('e:A a owl:Class; rdfs:label [].', 'unsupported literal'),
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

    def test_identifiers(self: Self) -> None:
        """Keep numeric and colliding URI suffixes distinct on import."""
        source = restore(read_graph('<urn:1> a <urn:A>. <urn:b:1> a <urn:A>.', 'ttl'))
        assert 'N1: <urn:1>' in source
        assert 'N1_2: <urn:b:1>' in source

    def test_named_restrictions(self: Self) -> None:
        """Group two named value restrictions under one class on import."""
        declarations = BOOLEAN + '. ' + BOOLEAN.replace('e:p ', 'e:q ')
        graph = read_graph(
            PREFIXES
            + declarations
            + """. e:A rdfs:subClassOf e:z, e:y .
e:z a owl:Restriction; owl:onProperty e:p; owl:hasValue true .
e:y a owl:Restriction; owl:onProperty e:q; owl:hasValue false .""",
            'ttl',
        )
        assert 'has_a:\n  A:\n    p: true\n    q: false' in restore(graph)


# !SECTION
