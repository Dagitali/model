"""
:mod:`tests.integration.test_i_interop` module.

Test RDF exchange and semantic graph comparisons.

Notes
-----
Check graph isomorphism after serialization and detect changes in meaning.
"""

import json
from collections.abc import Callable
from functools import partial
from typing import Self

import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from modellang_core import exchange, graphview
from tests import EXAMPLES
from tests.support import InvalidInputSuite, checked_field
from tests.support.cli import cli_output, invoke, invoke_json

# SECTION: CONSTANTS


build: Callable[[str], tuple[Graph, list[str]]] = exchange.build
encode: Callable[[Graph, str], str] = exchange.encode
read_graph: Callable[[str, str], Graph] = exchange.read_graph
restore: Callable[[Graph], str] = exchange.restore
diff: Callable[[Graph, Graph], dict[str, object]] = graphview.diff
html: Callable[[Graph], str] = graphview.html

FILE = EXAMPLES / 'interop/geometry.model'
SRC = FILE.read_text(encoding='utf-8')
EVIDENCE_DETAILS = (
    '    citation: Geometry worksheet, exercise 1\n    confidence: 0.98\n'
)
RECT_URI = 'uris:\n  Rect: <https://example.org/geometry#Rectangle>\n'


# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        (SRC.replace('0.98', '1.1'), 'confidence must be between'),
        (SRC.replace('S is_a RegularQuadrilateral', 'S is_a Square'), 'asserted fact'),
        (SRC + 'uris:\n  S: <https://example.org/geometry#Square>\n', 'duplicate URI'),
        (
            SRC.replace('Square: RegularQuadrilateral', 'Square: sides'),
            'expected predicate',
        ),
        ('ontology: Sample\nfacts:\n  - x is_a Animal\n', 'requires a typed ontology'),
    ],
    ids=['confidence', 'unasserted', 'duplicate-uri', 'predicate', 'untyped'],
)
class TestInvalidExports(InvalidInputSuite):
    """Reject malformed and untyped graph sources before serialization."""

    parse_input = staticmethod(build)


class TestExchange:
    """Exercise RDF exchange and semantic graph comparisons."""

    graph: Graph

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_graph(cls: type[Self]) -> None:
        """Build the read-only reference graph once for all formats."""
        cls.graph, _ = build(SRC)

    @pytest.mark.parametrize(
        ('source', 'changes', 'metadata'),
        [
            (SRC + 'facts:\n  - S is_a Rectangle\n', 0, 0),
            (SRC.replace('Rectangle', 'Rect') + RECT_URI, 0, 0),
            (SRC.replace('sides: 4', 'sides: 3'), 5, 0),
            (SRC.replace('0.98', '0'), 0, 1),
            (SRC.replace(EVIDENCE_DETAILS, ''), 0, 1),
        ],
        ids=['redundant', 'rename', 'value', 'confidence', 'source-only'],
    )
    def test_differences(
        self: Self,
        source: str,
        changes: int,
        metadata: int,
    ) -> None:
        """
        Distinguish semantic changes from provenance and URI-preserving edits.

        Parameters
        ----------
        source : str
            Modified geometry ontology.
        changes, metadata : int
            Expected replacements in graph statements and evidence.
        """
        graph, _ = build(source)
        result = diff(self.graph, graph)
        assert result['equivalent'] is (changes == 0)
        for key in ('added', 'removed'):
            assert len(checked_field(result, key, list)) == changes
            assert len(checked_field(result, 'metadata_' + key, list)) == metadata
        assert isomorphic(graph, build(restore(graph))[0])

    @pytest.mark.parametrize('rdf_format', sorted(exchange.FORMATS))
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
        graph = self.graph
        restored = read_graph(encode(graph, rdf_format), rdf_format)
        assert isomorphic(graph, restored)
        assert isomorphic(graph, build(restore(restored))[0])

    def test_cardinality(self: Self) -> None:
        """Retain both bounds of a required single-valued attribute."""
        source = SRC.replace('0..1', '1..1')
        graph = cli_output('export', '-', '--format', 'ttl', source=source)
        restored = cli_output('import', '-', '--format', 'ttl', source=graph)
        assert 'cardinality: 1..1' in restored

    def test_commands(self: Self) -> None:
        """Run graph exchange commands."""
        out = cli_output('prove', FILE)
        assert out.count('PROVED') == 2
        assert 'equivalent(' in out
        out = cli_output('export', FILE, '--format', 'owl')
        assert 'provenance:' in cli_output('import', '-', '--format', 'owl', source=out)
        assert invoke_json(dict, 'diff', FILE, FILE)['equivalent']
        assert 'Geometry worksheet' in cli_output('graph', FILE)

    def test_dictionary_projection(self: Self) -> None:
        """Require consent before losing attribution and inflection tags."""
        source = (EXAMPLES / 'language/mice.model').read_text(encoding='utf8')
        with pytest.raises(ValueError, match='Animals.Mouse dictionary metadata'):
            build(source)
        graph, omitted = exchange.build(source, project=True)
        assert 'Animals.Mouse dictionary metadata' in omitted
        assert 'mice' in encode(graph, 'ttl')

    def test_escape(self: Self) -> None:
        """Escape graph data in rendered output."""
        graph, _ = build(SRC.replace('Geometry worksheet', '</script>'))
        assert html(graph).count('</script>') == 1

    def test_external(self: Self) -> None:
        """Import an external graph."""
        graph = read_graph(
            """@prefix e: <https://example.org/#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        e:A rdfs:subClassOf e:B . e:x a e:A .""",
            'ttl',
        )
        src = restore(graph)
        cli_output('prove', '-', source=src + '\nproofs:\n  - x is_a B')

    @pytest.mark.parametrize('name', ['domain', 'range', 'max', 'equivalent'])
    def test_graph_property_identity(
        self: Self,
        name: str,
    ) -> None:
        """
        Separate user properties from built-in links with identical text.

        Parameters
        ----------
        name : str
            Local property name shared with a schema link.
        """
        graph, _ = build(SRC.replace('sides', name))
        payload = html(graph).split('const [title,nodes,links]=', 1)[1]
        (_, nodes, links), _ = json.JSONDecoder().raw_decode(payload)
        index = next(i for i, node in enumerate(nodes) if node[0] == name)
        assert any(predicate == name for _, predicate, _, _ in links)
        assert [
            (nodes[x][0], nodes[y][0])
            for x, predicate, y, _ in links
            if predicate == index
        ] == [('Quadrilateral', '4')]

    def test_graph_snapshot(self: Self) -> None:
        """Keep the offline worksheet and Turtle graph in sync with MODEL."""
        assert FILE.with_suffix('.html').read_text(encoding='utf8') == (
            html(self.graph) + '\n'
        )
        turtle = FILE.with_suffix('.ttl').read_text(encoding='utf8')
        assert isomorphic(self.graph, read_graph(turtle, 'ttl'))

    def test_nonliteral_label(self: Self) -> None:
        """Report a nonliteral SKOS label through the CLI diagnostic path."""
        source = (
            '<urn:A> a <http://www.w3.org/2002/07/owl#Class>; '
            '<http://www.w3.org/2004/02/skos/core#prefLabel> <urn:B> .'
        )
        code, output, error = invoke('import', '-', '--format', 'ttl', source=source)
        assert (code, output) == (2, '')
        assert 'E001 unsupported literal' in error

    @pytest.mark.parametrize('action', ['export', 'graph'])
    def test_projection(
        self: Self,
        action: str,
    ) -> None:
        """
        Report omitted propositions and retain the supported graph.

        Parameters
        ----------
        action : str
            Graph command that supports explicit projection.
        """
        source = SRC + 'propositions:\n  - Ready\n'
        code, output, warning = invoke(action, '-', '--project', source=source)
        assert code == 0
        assert 'Geometry.Ready' in warning
        if action == 'export':
            assert isomorphic(self.graph, read_graph(output, 'ttl'))
        else:
            assert output.strip() == html(self.graph).strip()

    def test_proposition_projection(self: Self) -> None:
        """Require explicit projection before omitting a proposition."""
        source = SRC + 'propositions:\n  - Ready\n'
        for command in [('export', '-'), ('graph', '-'), ('diff', '-', FILE)]:
            code, output, error = invoke(*command, source=source)
            assert code == 2
            assert not output
            assert 'outside the graph profile: Geometry.Ready' in error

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
        graph, _ = build(src)
        assert isomorphic(graph, build(restore(graph))[0])

    @pytest.mark.parametrize('ending', ['\n', '\r\n', '\r'], ids=['lf', 'crlf', 'cr'])
    def test_toon_unicode_separators(
        self: Self,
        ending: str,
    ) -> None:
        """
        Preserve Unicode separators in quoted cells across line endings.

        Parameters
        ----------
        ending : str
            Physical row delimiter for both TOON tables.
        """
        graph = read_graph(r'<urn:s> <urn:p> "a\u0085b\u2028c\u2029d"@en .', 'nt')
        encoded = encode(graph, 'toon').replace('\n', ending)
        assert isomorphic(graph, read_graph(encoded + ending, 'toon'))

    def test_unsupported(self: Self) -> None:
        """Identify unsupported exchange features."""
        src = (EXAMPLES / 'language/shapes.model').read_text(encoding='utf-8')
        with pytest.raises(ValueError, match='--project'):
            build(src)
        project = partial(exchange.build, project=True)
        assert project(src)[1] == ['Shapes.negative_1']


# !SECTION
