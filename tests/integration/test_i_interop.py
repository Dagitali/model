"""
:mod:`tests.integration.test_i_interop` module.

Test RDF exchange and semantic graph comparisons.

Notes
-----
Check graph isomorphism after serialization and detect changes in meaning.
"""

import json
from pathlib import Path
from typing import Self

import pytest
from rdflib.compare import isomorphic

from modellang_core.exchange import FORMATS, build, encode, read_graph, restore
from modellang_core.graphview import diff, html
from tests.support.cli import invoke

# SECTION: CONSTANTS


FILE = 'examples/interop/geometry.model'
SRC = Path(FILE).read_text()


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(params=sorted(FORMATS))
def rdf_format(request: pytest.FixtureRequest) -> str:
    """
    Select a supported RDF format for a round trip.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Parameter supplied by pytest.

    Returns
    -------
    str
        Serialization format.
    """
    assert isinstance(request.param, str)
    return request.param


# !SECTION


# SECTION: TESTS


class TestExchange:
    """Exercise RDF exchange and semantic graph comparisons."""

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
        code, out, err = invoke('prove', FILE)
        assert code == 0, err
        assert out.count('PROVED') == 2
        assert 'equivalent(' in out
        code, out, err = invoke('export', FILE, '--format', 'owl')
        assert code == 0, err
        assert 'provenance:' in invoke('import', '-', '--format', 'owl', source=out)[1]
        assert json.loads(invoke('diff', FILE, FILE)[1])['equivalent']
        assert 'Geometry worksheet' in invoke('graph', FILE)[1]

    def test_redundant(self: Self) -> None:
        """Handle redundant graph statements."""
        a = build(SRC)[0]
        b = build(SRC + 'facts:\n  - S is_a Rectangle\n')[0]
        assert diff(a, b)['equivalent']

    def test_rename(self: Self) -> None:
        """Compare graphs after renaming."""
        a = build(SRC)[0]
        b = build(
            SRC.replace('Rectangle', 'Rect')
            + 'uris:\n  Rect: <https://example.org/geometry#Rectangle>\n',
        )[0]
        assert diff(a, b)['equivalent']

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
        for src in [
            SRC.replace('0.98', '1.1'),
            SRC.replace(
                'statement: S is_a RegularQuadrilateral',
                'statement: S is_a Square',
            ),
            SRC + 'uris:\n  S: <https://example.org/geometry#Square>\n',
            SRC.replace('Square: RegularQuadrilateral', 'Square: sides'),
        ]:
            with pytest.raises(ValueError):
                build(src)

    def test_external(self: Self) -> None:
        """Import an external graph."""
        g = read_graph(
            """@prefix e: <https://example.org/#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        e:A rdfs:subClassOf e:B . e:x a e:A .""",
            'ttl',
        )
        src = restore(g)
        assert invoke('prove', '-', source=src + '\nproofs:\n  - x is_a B')[0] == 0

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
        code, out, err = invoke('prove', '-', source=src)
        assert code == 0, err
        g, _ = build(src)
        assert isomorphic(g, build(restore(g))[0])

    def test_unsupported(self: Self) -> None:
        """Identify unsupported exchange features."""
        src = Path('examples/language/shapes.model').read_text()
        with pytest.raises(ValueError, match='--project'):
            build(src)
        assert build(src, project=True)[1]
        with pytest.raises(ValueError):
            restore(read_graph('<urn:x> <urn:p> <urn:y> .', 'ttl'))

    def test_reject(self: Self) -> None:
        """Reject graphs outside the supported profile."""
        for fmt, src in [
            ('xml', '<!DOCTYPE rdf>'),
            ('jsonld', '{"@context":"https://example.org/"}'),
            (
                'toon',
                'terms[0]{kind,value,datatype,language}:\ntriples[1]{s,p,o}:\n  0,1,2',
            ),
        ]:
            with pytest.raises(ValueError):
                read_graph(src, fmt)

    def test_escape(self: Self) -> None:
        """Escape graph data in rendered output."""
        assert (
            html(build(SRC.replace('Geometry worksheet', '</script>'))[0]).count(
                '</script>',
            )
            == 1
        )


# !SECTION
