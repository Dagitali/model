"""
:mod:`tests.test_interop` module.

Test RDF exchange and semantic graph comparisons.

Notes
-----
Check graph isomorphism after serialization and detect changes in meaning.
"""

import json
from pathlib import Path
from unittest import TestCase

from rdflib.compare import isomorphic

from modellang_core.exchange import FORMATS, build, encode, read_graph, restore
from modellang_core.graphview import diff, html
from tests.test_release import invoke

# SECTION: CONSTANTS


FILE = 'examples/interop/geometry.model'
SRC = Path(FILE).read_text()


# !SECTION


# SECTION: TESTS


class ExchangeTests(TestCase):
    """Exercise RDF exchange and semantic graph comparisons."""

    def test_roundtrip(self):
        """Compare graphs after serialization and import."""
        g, _ = build(SRC)
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                h = read_graph(encode(g, fmt), fmt)
                self.assertTrue(isomorphic(g, h))
                self.assertTrue(isomorphic(g, build(restore(h))[0]))

    def test_commands(self):
        """Run graph exchange commands."""
        code, out, err = invoke('prove', FILE)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count('PROVED'), 2)
        self.assertIn('equivalent(', out)
        code, out, err = invoke('export', FILE, '--format', 'owl')
        self.assertEqual(code, 0, err)
        self.assertIn(
            'provenance:',
            invoke('import', '-', '--format', 'owl', source=out)[1],
        )
        self.assertTrue(json.loads(invoke('diff', FILE, FILE)[1])['equivalent'])
        self.assertIn('Geometry worksheet', invoke('graph', FILE)[1])

    def test_redundant(self):
        """Handle redundant graph statements."""
        a = build(SRC)[0]
        b = build(SRC + 'facts:\n  - S is_a Rectangle\n')[0]
        self.assertTrue(diff(a, b)['equivalent'])

    def test_rename(self):
        """Compare graphs after renaming."""
        a = build(SRC)[0]
        b = build(
            SRC.replace('Rectangle', 'Rect')
            + 'uris:\n  Rect: <https://example.org/geometry#Rectangle>\n',
        )[0]
        self.assertTrue(diff(a, b)['equivalent'])

    def test_changed_meaning(self):
        """Detect a change in graph meaning."""
        a = build(SRC)[0]
        b = build(SRC.replace('sides: 4', 'sides: 3'))[0]
        d = diff(a, b)
        self.assertFalse(d['equivalent'])
        self.assertEqual(len(d['added']), 5)
        self.assertEqual(len(d['removed']), 5)

    def test_evidence(self):
        """Compare provenance independently of graph content."""
        d = diff(build(SRC)[0], build(SRC.replace('0.98', '0'))[0])
        self.assertTrue(d['equivalent'])
        self.assertEqual(len(d['metadata_removed']), 1)
        self.assertEqual(len(d['metadata_added']), 1)

    def test_invalid(self):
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
            with self.assertRaises(ValueError):
                build(src)

    def test_external(self):
        """Import an external graph."""
        g = read_graph(
            """@prefix e: <https://example.org/#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        e:A rdfs:subClassOf e:B . e:x a e:A .""",
            'ttl',
        )
        src = restore(g)
        self.assertEqual(
            invoke('prove', '-', source=src + '\nproofs:\n  - x is_a B')[0],
            0,
        )

    def test_property(self):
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
        self.assertEqual(code, 0, err)
        g, _ = build(src)
        self.assertTrue(isomorphic(g, build(restore(g))[0]))

    def test_unsupported(self):
        """Identify unsupported exchange features."""
        src = Path('examples/language/shapes.model').read_text()
        with self.assertRaisesRegex(ValueError, '--project'):
            build(src)
        self.assertTrue(build(src, project=True)[1])
        with self.assertRaises(ValueError):
            restore(read_graph('<urn:x> <urn:p> <urn:y> .', 'ttl'))

    def test_reject(self):
        """Reject graphs outside the supported profile."""
        for fmt, src in [
            ('xml', '<!DOCTYPE rdf>'),
            ('jsonld', '{"@context":"https://example.org/"}'),
            (
                'toon',
                'terms[0]{kind,value,datatype,language}:\ntriples[1]{s,p,o}:\n  0,1,2',
            ),
        ]:
            with self.assertRaises(ValueError):
                read_graph(src, fmt)

    def test_escape(self):
        """Escape graph data in rendered output."""
        self.assertEqual(
            html(build(SRC.replace('Geometry worksheet', '</script>'))[0]).count(
                '</script>',
            ),
            1,
        )


# !SECTION
