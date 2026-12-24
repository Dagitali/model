"""
:mod:`tests.integration.test_i_explorer` module.

Test graph projections of reasoning results.

Notes
-----
Cover proof references, unresolved goals and escaping in exported views.
"""

import io
import json
from collections.abc import Mapping
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Self

from modellang_core import explore, explorer_html
from modellang_core.explorer import command
from tests import EXAMPLES

# SECTION: CONSTANTS


PLAN = EXAMPLES / 'analogy/transfer.model'


# !SECTION


# SECTION: FUNCTIONS


def view(
    example: str,
    title: str,
) -> dict[str, Any]:
    """
    Select a named graph view from an example.

    Parameters
    ----------
    example : str
        Base name of the example file.
    title : str
        Heading to display.

    Returns
    -------
    dict
        Graph with the requested title.
    """
    views = explore(EXAMPLES / (example + '.model'))['views']
    assert isinstance(views, list)
    graph = next(g for g in views if g['title'] == title)
    assert isinstance(graph, dict)
    return graph


def pairs(g: Mapping[str, Any]) -> set[tuple[str, str]]:
    """
    Collect the endpoint labels of each directed edge.

    Parameters
    ----------
    g : mapping
        Explorer view containing nodes and directed edges.

    Returns
    -------
    set
        Directed pairs of node labels.
    """
    return {
        (g['nodes'][e['source']]['label'], g['nodes'][e['target']]['label'])
        for e in g['edges']
    }


# !SECTION


# SECTION: TESTS


class TestExplorer:
    """Exercise graph projections of reasoning results."""

    def test_ontology(self: Self) -> None:
        """Inspect the ontology graph."""
        links = pairs(view('analogy/ecology', 'Ontology'))
        assert {
            ('Tree', 'Plant'),
            ('Oak', 'Tree'),
            ('Oak', 'Meadow'),
            ('Plant', 'grows_in'),
            ('grows_in', 'Habitat'),
        } <= links

    def test_inference(self: Self) -> None:
        """Trace inference edges."""
        g = view('analogy/ecology', 'Inferences')
        assert pairs(g) == {
            ('Oak is a Tree', 'Oak is a Plant'),
            ('Oak is a Plant', 'Oak is a Organism'),
        }
        assert sum(n['kind'] == 'Derived' for n in g['nodes']) == 2

    def test_lemma(self: Self) -> None:
        """Show lemma dependencies."""
        g = view('search/logic', 'Proofs')
        assert ('bird_animal', 'nonanimal') in pairs(g)
        assert 'step 1' in g['nodes'][0]['detail']

    def test_arithmetic(self: Self) -> None:
        """Display arithmetic evidence."""
        g = view('search/arithmetic', 'Proofs')
        assert 'Natural' in g['nodes'][0]['detail']
        assert g['nodes'][0]['status'] == 'PROVED'

    def test_unknown(self: Self) -> None:
        """Preserve unresolved goals in the graph."""
        g = view('search/open', 'Proofs')
        assert g['nodes'][0]['status'] == 'UNKNOWN'
        assert g['edges'] == []

    def test_mappings(self: Self) -> None:
        """Display theory mappings."""
        g = view('analogy/transfer', 'Analogies')
        assert ('Tree', 'Graduate') in pairs(g)
        assert sum(e['label'] == 'maps to' for e in g['edges']) == 7
        assert sum(n['status'] == 'PROVED' for n in g['nodes']) == 6

    def test_transfer(self: Self) -> None:
        """Inspect transferred relationships."""
        for name, status in [('transfer', 'TRANSFERRED'), ('partial', 'BLOCKED')]:
            g = view('analogy/' + name, 'Proofs')
            results = [n for n in g['nodes'] if n['kind'] == 'Transfer']
            assert [n['status'] for n in results] == [status, status]
            for node in results:
                assert {
                    e['label'] for e in g['edges'] if e['target'] == node['id']
                } == {'original', 'translation'}
                if status == 'BLOCKED':
                    assert 'unverified mapping' in node['detail']

    def test_references(self: Self) -> None:
        """Resolve graph references."""
        for source in [
            'standard.model',
            'geometry.model',
            'analogy/transfer.model',
            'analogy/partial.model',
            'search/logic.model',
        ]:
            for g in explore(EXAMPLES / source)['views']:
                assert [n['id'] for n in g['nodes']] == list(range(len(g['nodes'])))
                for e in g['edges']:
                    for k in ('source', 'target'):
                        assert e[k] in range(len(g['nodes']))

    def test_escaping(self: Self) -> None:
        """Escape embedded graph data."""
        data = explore(PLAN)
        data['name'] = '</script><script>alert(1)</script>'
        html = explorer_html(data)
        assert html.count('</script>') == 1
        assert 'innerHTML' not in html
        assert '/*DATA*/' not in html
        assert "default-src 'none'" in html

    def test_json(self: Self) -> None:
        """Serialize views as JSON."""
        with redirect_stdout(io.StringIO()) as f:
            assert command([str(PLAN), '--json']) == 0
        assert json.loads(f.getvalue())['status'] == 'VERIFIED'

    def test_no_overwrite(self: Self) -> None:
        """Protect existing output files."""
        with TemporaryDirectory() as d, redirect_stderr(io.StringIO()):
            p = Path(d) / 'sample.html'
            args = [str(PLAN), '-o', str(p)]
            assert command(args) == 0
            initial = p.read_bytes()
            assert command(args) == 2
            assert initial == p.read_bytes()

    def test_error(self: Self) -> None:
        """Report explorer input errors."""
        with redirect_stderr(io.StringIO()):
            assert command([str(EXAMPLES / 'missing.model')]) == 2


# !SECTION
