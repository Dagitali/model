"""
:mod:`tests.integration.interop.test_i_graphview` module.

Check graph differences, provenance, and the HTML viewer.
"""

import json
from typing import Self

import pytest
from rdflib.compare import isomorphic

from modellang_core.interop.exchange import build, read_graph, restore
from modellang_core.interop.graphview import diff, html
from tests import EXAMPLES
from tests.support import checked_field

# SECTION: CONSTANTS


FILE = EXAMPLES / 'interop/geometry.model'
SRC = FILE.read_text(encoding='utf-8')
EVIDENCE_DETAILS = (
    '    citation: Geometry worksheet, exercise 1\n    confidence: 0.98\n'
)
RECT_URI = 'uris:\n  Rect: <https://example.org/geometry#Rectangle>\n'


# !SECTION


# SECTION: TESTS


class TestGraphView:
    """Compare graph meaning and evidence across edits."""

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
        result = diff(build(SRC)[0], graph)
        assert result['equivalent'] is (changes == 0)
        for key in ('added', 'removed'):
            assert len(checked_field(result, key, list)) == changes
            assert len(checked_field(result, 'metadata_' + key, list)) == metadata
        assert isomorphic(graph, build(restore(graph))[0])

    def test_escape(self: Self) -> None:
        """Escape graph data in rendered output."""
        graph, _ = build(SRC.replace('Geometry worksheet', '</script>'))
        assert html(graph).count('</script>') == 1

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
        graph, _ = build(SRC)
        assert FILE.with_suffix('.html').read_text(encoding='utf8') == (
            html(graph) + '\n'
        )
        turtle = FILE.with_suffix('.ttl').read_text(encoding='utf8')
        assert isomorphic(graph, read_graph(turtle, 'ttl'))


# !SECTION
