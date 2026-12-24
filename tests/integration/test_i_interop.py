"""
:mod:`tests.integration.test_i_interop` module.

Test RDF exchange and semantic graph comparisons.

Notes
-----
Check graph isomorphism after serialization and detect changes in meaning.
"""

from typing import Self

import pytest
from rdflib.compare import isomorphic

from modellang_core.exchange import FORMATS, build, encode, read_graph, restore
from modellang_core.graphview import diff, html
from tests import EXAMPLES
from tests.support.cli import cli_output, invoke_json

# SECTION: CONSTANTS


FILE = EXAMPLES / 'interop/geometry.model'
SRC = FILE.read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


class TestExchange:
    """Exercise RDF exchange and semantic graph comparisons."""

    @pytest.mark.parametrize('rdf_format', sorted(FORMATS))
    def test_roundtrip(
        self: Self,
        rdf_format: str,
    ) -> None:
        """
        Compare graphs after serialization and import.

        Parameters
        ----------
        rdf_format : str
            Serialization format under test.
        """
        graph, _ = build(SRC)
        restored = read_graph(encode(graph, rdf_format), rdf_format)
        assert isomorphic(graph, restored)
        assert isomorphic(graph, build(restore(restored))[0])

    def test_commands(self: Self) -> None:
        """Run graph exchange commands."""
        out = cli_output('prove', FILE)
        assert out.count('PROVED') == 2
        assert 'equivalent(' in out
        out = cli_output('export', FILE, '--format', 'owl')
        assert 'provenance:' in cli_output('import', '-', '--format', 'owl', source=out)
        assert invoke_json(dict, 'diff', FILE, FILE)['equivalent']
        assert 'Geometry worksheet' in cli_output('graph', FILE)

    @pytest.mark.parametrize(
        'source',
        [
            SRC + 'facts:\n  - S is_a Rectangle\n',
            SRC.replace('Rectangle', 'Rect')
            + 'uris:\n  Rect: <https://example.org/geometry#Rectangle>\n',
        ],
        ids=['redundant-fact', 'renamed-class'],
    )
    def test_equivalence(
        self: Self,
        source: str,
    ) -> None:
        """
        Keep meaning intact across redundant facts and URI-preserving renames.

        Parameters
        ----------
        source : str
            Modified geometry ontology.
        """
        assert diff(build(SRC)[0], build(source)[0])['equivalent']

    def test_cardinality(self: Self) -> None:
        """Retain both bounds of a required single-valued attribute."""
        source = SRC.replace('0..1', '1..1')
        graph = cli_output('export', '-', '--format', 'ttl', source=source)
        restored = cli_output('import', '-', '--format', 'ttl', source=graph)
        assert 'cardinality: 1..1' in restored

    def test_changed_meaning(self: Self) -> None:
        """Detect a change in graph meaning."""
        a = build(SRC)[0]
        b = build(SRC.replace('sides: 4', 'sides: 3'))[0]
        d = diff(a, b)
        assert not d['equivalent']
        assert len(d['added']) == 5
        assert len(d['removed']) == 5

    def test_evidence(self: Self) -> None:
        """Compare provenance independently of graph content."""
        d = diff(build(SRC)[0], build(SRC.replace('0.98', '0'))[0])
        assert d['equivalent']
        assert len(d['metadata_removed']) == 1
        assert len(d['metadata_added']) == 1

    def test_invalid(self: Self) -> None:
        """Reject malformed graph input."""
        statement = 'statement: S is_a RegularQuadrilateral'
        for source, reason in [
            (SRC.replace('0.98', '1.1'), 'confidence must be between'),
            (SRC.replace(statement, 'statement: S is_a Square'), 'asserted fact'),
            (
                SRC + 'uris:\n  S: <https://example.org/geometry#Square>\n',
                'duplicate URI',
            ),
            (
                SRC.replace('Square: RegularQuadrilateral', 'Square: sides'),
                'expected predicate',
            ),
        ]:
            with pytest.raises(ValueError, match=reason):
                build(source)

    def test_external(self: Self) -> None:
        """Import an external graph."""
        g = read_graph(
            """@prefix e: <https://example.org/#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        e:A rdfs:subClassOf e:B . e:x a e:A .""",
            'ttl',
        )
        src = restore(g)
        cli_output('prove', '-', source=src + '\nproofs:\n  - x is_a B')

    def test_property(self: Self) -> None:
        """Preserve property statements."""
        src = """ontology: People
version: 1
classes:
  - Person
relations:
  knows:
    domain: Person
    range: Person
  recognizes:
    domain: Person
    range: Person
equivalent:
  knows: recognizes
instances:
  Ada: Person
  Bob: Person
facts:
  - Ada knows Bob
proofs:
  - Ada recognizes Bob
"""
        cli_output('prove', '-', source=src)
        g, _ = build(src)
        assert isomorphic(g, build(restore(g))[0])

    def test_unsupported(self: Self) -> None:
        """Identify unsupported exchange features."""
        with pytest.raises(ValueError, match='requires a typed ontology'):
            build('ontology: Sample\nfacts:\n  - x is_a Animal\n')
        src = (EXAMPLES / 'language/shapes.model').read_text(encoding='utf8')
        with pytest.raises(ValueError, match='--project'):
            build(src)
        assert build(src, project=True)[1]
        with pytest.raises(ValueError, match='expected distinct classes'):
            restore(read_graph('<urn:x> <urn:p> <urn:y> .', 'ttl'))

    def test_escape(self: Self) -> None:
        """Escape graph data in rendered output."""
        graph, _ = build(SRC.replace('Geometry worksheet', '</script>'))
        assert html(graph).count('</script>') == 1


# !SECTION
