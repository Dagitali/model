"""Semantic checks across source, proof engine, English, database and editor."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Database, close, dump_ir, parse, serialize
from modellang_core.concept_language import decode, encode, reasons
from modellang_core.editor import Doc, Workspace
from modellang_core.language import validate_program
from tests.support.headers import compatibility_header
from tests.test_release import invoke

ROOT = Path('examples/concepts')
G = (ROOT / 'geometry.model').read_text()
C = (ROOT / 'classification.model').read_text()
P = (ROOT / 'components.model').read_text()
BAD = G + 'facts:\n  - ABCD has_a sides 3\n'


def closure(s):
    _, facts, rules, _ = parse(s)
    return close(facts, rules)[0]


class Concepts(TestCase):
    def test_proofs(self):
        for s, count in [(G, 3), (C, 4), (P, 1)]:
            code, out, err = invoke('prove', '-', source=s)
            self.assertEqual(code, 0, err)
            self.assertEqual(out.count('PROVED goal'), count)

    def test_necessary(self):
        s = (
            G.replace('ABCD: Square', 'ABCD: Polygon')
            + 'facts:\n  - ABCD has_a sides 4\n'
        )
        self.assertNotIn(('isa', 'Geometry.ABCD', 'Geometry.Quadrilateral'), closure(s))

    def test_sufficient(self):
        facts = closure(C)
        self.assertIn(
            ('isa', 'Classification.Frame', 'Classification.Quadrilateral'),
            facts,
        )
        self.assertNotIn(
            ('isa', 'Classification.Frame', 'Classification.Square'),
            facts,
        )
        self.assertIn(('isa', 'Classification.Tile', 'Classification.Rhombus'), facts)
        self.assertNotIn(
            ('isa', 'Classification.Tile', 'Classification.Square'),
            closure(C.replace('    iff: true\n    equivalent_to', '    equivalent_to')),
        )

    def test_equivalence(self):
        facts = closure(C.replace('Tile: Rectangle', 'Tile: RegularQuadrilateral'))
        self.assertIn(('isa', 'Classification.Tile', 'Classification.Rectangle'), facts)
        self.assertIn(('isa', 'Classification.Tile', 'Classification.Symmetric'), facts)

    def test_disjoint(self):
        with self.assertRaisesRegex(ValueError, 'disjoint'):
            validate_program(parse(G + 'facts:\n  - ABCD instance_of Triangle\n'))

    def test_conflict(self):
        code, _, err = invoke('check', '-', source=BAD)
        self.assertEqual(code, 2)
        for part in (
            'CONTRADICTION',
            'Square',
            'Quadrilateral',
            'sides 3',
            'sides 4',
            'Asserted',
        ):
            self.assertIn(part, err)

    def test_multiple_inheritance_conflict(self):
        with self.assertRaisesRegex(ValueError, 'CONTRADICTION'):
            validate_program(
                parse(
                    G.replace('    disjoint_with: Quadrilateral', '').replace(
                        'is: Rectangle',
                        'is: [Rectangle, Triangle]',
                    ),
                ),
            )

    def test_parts(self):
        facts = closure(P.replace('prove:', '  - Battery depends_on Hub\nprove:'))
        self.assertIn(
            ('Components.part_of', 'Components.Hub', 'Components.Bicycle'),
            facts,
        )
        self.assertNotIn(
            ('Components.depends_on', 'Components.Controller', 'Components.Hub'),
            facts,
        )
        self.assertNotIn(
            ('Components.part_of', 'Components.Bicycle', 'Components.Hub'),
            facts,
        )

    def test_english(self):
        s = encode((ROOT / 'classes.txt').read_text(), 'Shapes')
        self.assertIn('Shapes.ABCD is a Shapes.Quadrilateral because', reasons(s))
        self.assertIn('Every Square is a Rectangle.', decode(s))
        self.assertEqual(invoke('roundtrip', '-', source=s)[0], 0)

    def test_roundtrip(self):
        for s in (G, C, P):
            self.assertEqual(
                dump_ir(parse(encode(decode(s), parse(s)[0]))),
                dump_ir(parse(s)),
            )
            self.assertEqual(dump_ir(parse(s)), dump_ir(parse(serialize(parse(s)))))

    def test_loss_prevention(self):
        with self.assertRaisesRegex(ValueError, 'outside concept English'):
            decode(G + 'axioms:\n  test: Square(ABCD)\n')
        with self.assertRaises(ValueError):
            encode('Maybe every square is a rectangle.')
        with self.assertRaises(ValueError):
            decode('ontology: Legacy')

    def test_db(self):
        with Database(':memory:') as db:
            db.load(G)
            with self.assertRaisesRegex(ValueError, 'CONTRADICTION'):
                db.load(BAD)
            self.assertEqual(len(db.history()), 1)
            self.assertEqual(
                db.query('SELECT ?x FROM Geometry WHERE ?x instance_of Polygon')[
                    'rows'
                ],
                [['Geometry.ABCD']],
            )
            self.assertEqual(
                db.why('Geometry', 'ABCD has_a sides 4')[-1]['atom'][-1],
                '4',
            )

    def test_imports(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'geometry.model').write_text(G)
            source = """ontology: Entry
version: 1
imports:
  geo: geometry.model
classes:
  Tile:
    is: geo.Square
instances:
  Blue: Tile
prove:
  - Blue has_a geo.sides 4
"""
            self.assertIn('Geometry.sides 4', reasons(source, root / 'entry.model'))

    def test_rejections(self):
        for s in [
            G.replace('version: 1', compatibility_header(16)),
            G.replace('is: Polygon', 'is: Missing'),
            G.replace('is: Rectangle', 'is: [Rectangle, Rectangle]'),
            G.replace('sides: 4', 'sides: false'),
            G.replace('has:', 'iff: true\n    has:'),
            G.replace('is: Rectangle', 'iss: Rectangle'),
            G.replace('sides: Natural', 'sides: Text'),
        ]:
            with self.subTest(source=s), self.assertRaises(ValueError):
                parse(s)

    def test_editor(self):
        doc = Doc((ROOT / 'geometry.model').resolve(), G)
        self.assertEqual(doc.diagnostics(), [])
        self.assertEqual(len(doc.proofs()), 3)
        self.assertNotIn('where', doc.symbols)
        self.assertEqual(doc.symbols['sides'][0], 'attributes')
        items = Workspace().complete(doc, dict(line=5, character=4))
        self.assertIn('disjoint_with', {i['label'] for i in items})
