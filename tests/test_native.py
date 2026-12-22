import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import modellang_core as model
from modellang_core.syntax import dump_ir, parse, serialize


def read(name):
    return Path('examples', name + '.model').read_text()


def run(source, path=None):
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = model.run(source, path)
    return ok, buf.getvalue()


class NativeTests(unittest.TestCase):
    def test_equivalence(self):
        self.assertEqual(
            dump_ir(parse(read('shapes'))),
            dump_ir(parse(read('shapes_table'))),
        )
        for name in ('shapes', 'shapes_table'):
            ok, out = run(read(name))
            self.assertTrue(ok)
            self.assertIn('R | 4\nS | 4', out)
            self.assertIn('is_a(Square,Rhombus)', out)
            self.assertIn('is_a(Square,Rectangle)', out)

    def test_formats(self):
        for path in Path('examples').rglob('*.model'):
            before = parse(path.read_text(), path)
            for table in (True, False):
                with self.subTest(path=path, table=table):
                    src = serialize(before, table)
                    after = parse(src, path)
                    self.assertEqual(run(src, path)[0], run(path.read_text(), path)[0])
                    self.assertEqual(
                        set(model.close(*before[1:3])[0]),
                        set(model.close(*after[1:3])[0]),
                    )
                    self.assertEqual(serialize(after, table), src)
                    if path.parent.name != 'legacy':
                        self.assertEqual(dump_ir(before), dump_ir(after))

    def test_english(self):
        src = Path('examples/geometry.txt').read_text()
        for table in (False, True):
            native = serialize(parse(model.encode(src, 'Geometry')), table)
            self.assertEqual(model.decode(native), model.decode(read('geometry')))
            self.assertTrue(run(native)[0])

    def test_grouped_instances(self):
        ok, out = run(read('numbers'))
        self.assertTrue(ok)
        self.assertIn('even_primes\n?n\n2\n(1 rows)', out)
        self.assertIn(
            ('isa', '2', 'Integer'),
            model.close(*parse(read('numbers'))[1:3])[0],
        )

    def test_no_existence(self):
        src = 'ontology: Test\nclasses:\n  A:\n    B:\nproofs:\n  - B is_a A'
        self.assertFalse(run(src)[0])

    def test_multiple_heads(self):
        src = """ontology: T
instances:
  a: A
rules:
  derive:
    given: ?x is_a A
    infer:
      - ?x is_a B
      - ?x is_a C
proofs:
  - a is_a B
  - a is_a C"""
        self.assertTrue(run(src)[0])
        self.assertTrue(run(serialize(parse(src), True))[0])

    def test_symbolic(self):
        ok, out = run(read('sets'))
        self.assertTrue(ok)
        self.assertIn('PROVED nested', out)

    def test_theorems_are_not_rules(self):
        src = """ontology: Test
instances:
  a: A
theorems:
  converse:
    if: ?x is_a A
    then: ?x is_a B
proofs:
  - a is_a B"""
        self.assertEqual(run(src)[1].count('UNKNOWN'), 2)

    def test_malformed(self):
        for bad in [
            'version: 1.0',
            'ontology: Other',
            'unrecognized: text',
            'rules:',
            'is_a:\n    T: X',
            'is_a:\n T: X',
            'is_a:\n\tT: X',
            'is_a:\n  T: [X,]',
            'instances:\n  a: A\n  a: B',
            'facts:\n  - ?x is_a A',
            'rules:\n  test: ?x is_a A ⇒ ?y is_a B',
            'instances[2]{entity,class}:\n  a,A',
            'instances{entity,class}:\n  a,A,B',
            'properties{a,b,b}:\n  a,b,c',
            'queries:\n  q:\n    select: ?y\n    where: ?x is_a A',
            'has_a:\n  T:\n    count: ?x',
            'proofs:\n  - ?x is_a A',
        ]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'line '):
                parse('ontology: Test\n' + bad)
