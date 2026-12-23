"""
:mod:`tests.test_explorer` module.

Test graph projections of reasoning results.

Notes
-----
Cover proof references, unresolved goals and escaping in exported views.
"""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core import explore, explorer_html
from modellang_core.explorer import command

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples'
PLAN = D / 'analogy/transfer.model'


# !SECTION


# SECTION: FUNCTIONS


def view(example, title):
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
    return next(
        g for g in explore(D / (example + '.model'))['views'] if g['title'] == title
    )


def pairs(g):
    """
    Collect the endpoint labels of each directed edge.

    Parameters
    ----------
    g : Graph
        RDF graph to inspect.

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


class Explorer(unittest.TestCase):
    """Exercise graph projections of reasoning results."""

    def test_ontology(self):
        """Inspect the ontology graph."""
        links = pairs(view('analogy/ecology', 'Ontology'))
        self.assertTrue(
            {
                ('Tree', 'Plant'),
                ('Oak', 'Tree'),
                ('Oak', 'Meadow'),
                ('Plant', 'grows_in'),
                ('grows_in', 'Habitat'),
            }
            <= links,
        )

    def test_inference(self):
        """Trace inference edges."""
        g = view('analogy/ecology', 'Inferences')
        self.assertEqual(
            pairs(g),
            {
                ('Oak is a Tree', 'Oak is a Plant'),
                ('Oak is a Plant', 'Oak is a Organism'),
            },
        )
        self.assertEqual(sum(n['kind'] == 'Derived' for n in g['nodes']), 2)

    def test_lemma(self):
        """Show lemma dependencies."""
        g = view('search/logic', 'Proofs')
        self.assertIn(('bird_animal', 'nonanimal'), pairs(g))
        self.assertIn('step 1', g['nodes'][0]['detail'])

    def test_arithmetic(self):
        """Display arithmetic evidence."""
        g = view('search/arithmetic', 'Proofs')
        self.assertIn('Natural', g['nodes'][0]['detail'])
        self.assertEqual(g['nodes'][0]['status'], 'PROVED')

    def test_unknown(self):
        """Preserve unresolved goals in the graph."""
        g = view('search/open', 'Proofs')
        self.assertEqual(g['nodes'][0]['status'], 'UNKNOWN')
        self.assertEqual(g['edges'], [])

    def test_mappings(self):
        """Display theory mappings."""
        g = view('analogy/transfer', 'Analogies')
        self.assertIn(('Tree', 'Graduate'), pairs(g))
        self.assertEqual(sum(e['label'] == 'maps to' for e in g['edges']), 7)
        self.assertEqual(sum(n['status'] == 'PROVED' for n in g['nodes']), 6)

    def test_transfer(self):
        """Inspect transferred relationships."""
        for name, status in [('transfer', 'TRANSFERRED'), ('partial', 'BLOCKED')]:
            g = view('analogy/' + name, 'Proofs')
            results = [n for n in g['nodes'] if n['kind'] == 'Transfer']
            self.assertEqual([n['status'] for n in results], [status, status])
            for node in results:
                self.assertEqual(
                    {e['label'] for e in g['edges'] if e['target'] == node['id']},
                    {'original', 'translation'},
                )
                if status == 'BLOCKED':
                    self.assertIn('unverified mapping', node['detail'])

    def test_references(self):
        """Resolve graph references."""
        for source in [
            'standard.model',
            'geometry.model',
            'analogy/transfer.model',
            'analogy/partial.model',
            'search/logic.model',
        ]:
            for g in explore(D / source)['views']:
                self.assertEqual(
                    [n['id'] for n in g['nodes']],
                    list(range(len(g['nodes']))),
                )
                for e in g['edges']:
                    for k in ('source', 'target'):
                        self.assertIn(e[k], range(len(g['nodes'])))

    def test_escaping(self):
        """Escape embedded graph data."""
        data = explore(PLAN)
        data['name'] = '</script><script>alert(1)</script>'
        html = explorer_html(data)
        self.assertEqual(html.count('</script>'), 1)
        self.assertNotIn('innerHTML', html)
        self.assertNotIn('/*DATA*/', html)
        self.assertIn("default-src 'none'", html)

    def test_json(self):
        """Serialize views as JSON."""
        with redirect_stdout(io.StringIO()) as f:
            self.assertEqual(command([str(PLAN), '--json']), 0)
        self.assertEqual(json.loads(f.getvalue())['status'], 'VERIFIED')

    def test_no_overwrite(self):
        """Protect existing output files."""
        with TemporaryDirectory() as d, redirect_stderr(io.StringIO()):
            p = Path(d) / 'sample.html'
            args = [str(PLAN), '-o', str(p)]
            self.assertEqual(command(args), 0)
            initial = p.read_bytes()
            self.assertEqual(command(args), 2)
            self.assertEqual(initial, p.read_bytes())

    def test_error(self):
        """Report explorer input errors."""
        with redirect_stderr(io.StringIO()):
            self.assertEqual(command([str(D / 'missing.model')]), 2)


# !SECTION
