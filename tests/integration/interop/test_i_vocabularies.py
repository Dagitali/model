"""
:mod:`tests.integration.interop.test_i_vocabularies` module.

Exercise vocabulary import, validation, projection, and serialization.
"""

from typing import Self

import pytest
from rdflib.compare import isomorphic

from modellang_core.interop import exchange
from modellang_core.interop.exchange import build, encode, read_graph, restore
from tests import EXAMPLES
from tests.support.cli import cli_output, invoke

# SECTION: CONSTANTS


CATALOG = (EXAMPLES / 'interop/catalog.ttl').read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


class TestVocabularies:
    """Check the supported graph profile through MODEL and the CLI."""

    @pytest.mark.parametrize('rdf_format', sorted(exchange.FORMATS))
    def test_catalog(
        self: Self,
        rdf_format: str,
    ) -> None:
        """
        Round-trip a third-party collection through the canonical profile.

        Parameters
        ----------
        rdf_format : str
            Serialization used between MODEL imports.
        """
        original = read_graph(CATALOG, 'ttl')
        before = set(original)
        source = restore(original)
        assert set(original) == before
        assert 'disjoint_with: [Journal]' in source
        assert 'cardinality: 1..1' in source
        assert 'en: maps | charts' in source
        assert 'es: mapas' in source
        assert 'Maps broader Geography' in source
        assert 'Maps is_a Geography' not in source
        graph, losses = build(source)
        assert not losses
        result = restore(read_graph(encode(graph, rdf_format), rdf_format))
        assert isomorphic(graph, build(result)[0])

    def test_catalog_validation(self: Self) -> None:
        """Enforce imported disjointness and bounds as MODEL constraints."""
        source = restore(read_graph(CATALOG, 'ttl'))
        cli_output('check', '-', source=source)
        for invalid in (
            source.replace('  - Atlas has_a pages 42', ''),
            source + '\n  - Atlas is_a Journal',
        ):
            status, _, diagnostic = invoke('check', '-', source=invalid)
            assert status == 2
            assert 'Atlas' in diagnostic

    def test_compact_jsonld(self: Self) -> None:
        """Read one anonymous graph with local vocabulary prefixes."""
        data = """{
          "@context": {"e": "urn:catalog:", "skos": "http://www.w3.org/2004/02/skos/core#"},
          "@graph": [{"@id": "e:Maps", "@type": "skos:Concept",
                      "skos:prefLabel": {"@value": "cartes", "@language": "fr"},
                      "skos:related": {"@id": "e:Atlases"}}]
        }"""
        source = cli_output('import', '-', '--format', 'jsonld', source=data)
        assert 'fr: cartes' in source
        assert 'Maps related Atlases' in source
        assert 'Maps: <urn:catalog:Maps>' in source

    def test_import_projection(self: Self) -> None:
        """Require consent and identify each omitted annotation on stderr."""
        source = """@prefix s: <http://www.w3.org/2004/02/skos/core#> .
        <urn:Maps> a s:Concept; s:definition "A collection"@en; s:note "Review" ."""
        code, output, error = invoke('import', '-', source=source)
        assert (code, output) == (2, '')
        assert '--project' in error
        code, output, error = invoke('import', '-', '--project', source=source)
        assert code == 0
        assert 'Maps is_a Concept' in output
        assert 'Omitted RDF annotations' in error
        assert '<urn:Maps>' in error and 'definition' in error and 'note' in error
        assert 'A collection' in error and 'Review' in error
        assert 'A collection' not in output
        code, output, error = invoke(
            'import',
            '-',
            '--project',
            source=source
            + '\n<urn:Maps> <http://www.w3.org/2002/07/owl#sameAs> <urn:Other> .',
        )
        assert (code, output) == (2, '')
        assert 'sameAs' in error


# !SECTION
