"""
:mod:`tests.test_category` module.

Test finite categories and the facts derived from them.

Notes
-----
Check identities, inverses and witnesses to failures of associativity.
"""

from itertools import product
from pathlib import Path
from unittest import TestCase

from modellang_core.category import check_table, evaluate
from modellang_core.certificates import checked
from modellang_core.logic import close
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/math/category.model'
SRC = FILE.read_text().split('prove:')[0]
HEADER = SRC.split('  Chain:')[0]


# !SECTION


# SECTION: TESTS


class CategoryTests(TestCase):
    """Exercise finite categories and the facts derived from them."""

    @classmethod
    def setUpClass(cls):
        """Load the shared category example for the class."""
        cls.program = checked(SRC, FILE)
        cls.proof = close(*cls.program[1:3])[0]

    def test_chain(self):
        """Compose arrows in a chain."""
        chain = self.program[1].categories['Chain']
        self.assertEqual((len(chain.table), chain.triples), (20, 35))
        self.assertEqual(chain.compose('f', 'g'), 'fg')
        self.assertEqual(chain.compose('idA', 'f'), 'f')
        self.assertEqual(chain.compose('f', 'idB'), 'f')
        self.assertEqual(chain.compose('fg', 'h'), chain.compose('f', 'gh'))
        with self.assertRaises(ValueError):
            chain.compose('g', 'f')

    def test_proofs(self):
        """Check proofs about derived category facts."""
        for p, x, y in [
            ('isa', 'Chain', 'VerifiedCategory'),
            ('isa', 'flip', 'Isomorphism'),
            ('isa', 'idA', 'Identity'),
        ]:
            self.assertIn((p, 'Diagrams.' + x, 'StdCategory.' + y), self.proof)
        self.assertNotIn(('isa', 'Diagrams.f', 'StdCategory.Isomorphism'), self.proof)
        for rel, result in [('first', 'f'), ('second', 'g'), ('result', 'fg')]:
            self.assertIn(
                ('StdCategory.' + rel, 'Diagrams.f_then_g', 'Diagrams.' + result),
                self.proof,
            )

    def test_empty_and_discrete(self):
        """Handle empty and discrete categories."""
        program = checked(
            HEADER
            + '  Empty:\n    objects: []\n  Singleton:\n    objects:\n      X: unit\n',
            FILE,
        )
        self.assertEqual(evaluate(['table', 'Empty'], program), 'No composable pairs.')
        self.assertIn(
            '1 object, 1 morphism, 1 composable pair, 1 composable triple ',
            evaluate(['report'], program),
        )
        self.assertEqual(
            evaluate(['table', 'Singleton'], program),
            'unit then unit = unit',
        )

    def test_distinct_inverses(self):
        """Distinguish inverse arrows."""
        program = checked(
            HEADER
            + """  Pair:
    composition:
      forward then back: one
      back then forward: two
    morphisms:
      forward: X → Y
      back: Y -> X
    objects:
      X: one
      Y: two
""",
            FILE,
        )
        proof = close(*program[1:3])[0]
        self.assertIn(
            ('StdCategory.inverse_of', 'Diagrams.forward', 'Diagrams.back'),
            proof,
        )

    def test_associativity_witness(self):
        """Report a witness to failed associativity."""
        src = SRC.replace(
            '      fgh: A -> D',
            '      fgh: A -> D\n      alt: A -> D',
        ).replace('f then gh: fgh', 'f then gh: alt')
        with self.assertRaisesRegex(ValueError, r'associativity fails.*= fgh.*= alt'):
            checked(src, FILE)

    def test_three_element_tables(self):
        # Every possible binary operation on three arrows with a fixed unit.
        """Enumerate small composition tables."""
        names = ('e', 'a', 'b')
        arrows = {f: ('X', 'X') for f in names}
        for results in product(names, repeat=4):
            table = dict(zip(product(('a', 'b'), repeat=2), results, strict=False))

            def op(x, y, table=table):
                """
                Compose two elements using the table and its identity.

                Parameters
                ----------
                x : str
                    First element in the composition.
                y : str
                    Second element in the composition.
                table : dict, optional
                    Product indexed by a pair of nonidentity elements.

                Returns
                -------
                object
                    Element produced by the composition.
                """
                return y if x == 'e' else x if y == 'e' else table[x, y]

            associative = all(
                op(op(x, y), z) == op(x, op(y, z))
                for x, y, z in product(names, repeat=3)
            )
            if associative:
                self.assertEqual(check_table({'X': 'e'}, arrows, table).triples, 27)
            else:
                with self.assertRaisesRegex(ValueError, 'associativity'):
                    check_table({'X': 'e'}, arrows, table)

    def test_identity_failures(self):
        """Detect violations of identity laws."""
        for pair, side in [('keep then flip', 'right'), ('flip then keep', 'left')]:
            with self.assertRaisesRegex(ValueError, side + ' identity fails'):
                checked(SRC + f'      {pair}: keep\n', FILE)
        checked(SRC + '      flip then keep: flip\n', FILE)

    def test_missing(self):
        """Detect missing composition entries."""
        with self.assertRaisesRegex(ValueError, 'missing composition f then g'):
            checked(SRC.replace('      f then g: fg\n', ''), FILE)

    def test_invalid_types(self):
        """Reject arrows with incompatible endpoints."""
        for old, new, why in [
            ('f then g: fg', 'g then f: fg', 'cannot compose'),
            ('f then g: fg', 'f then g: gh', 'must have type'),
            ('f then g: fg', 'f then g: bad', 'unknown morphism'),
            ('A -> B', 'X -> B', 'undeclared endpoint'),
        ]:
            with self.assertRaisesRegex(ValueError, why):
                checked(SRC.replace(old, new), FILE)

    def test_bad_declarations(self):
        """Reject malformed categories."""
        for old, new in [
            ('std.category', 'std.si'),
            ('B: idB', 'B: idA'),
            ('Bit: keep', 'A: keep'),
            ('fgh: A', 'f_then_g: A'),
            ('objects:', 'points:'),
            ('g then h', 'g after h'),
            ('f then gh: fgh', 'f then g: fg'),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                checked(SRC.replace(old, new), FILE)

    def test_cli(self):
        """Run category commands."""
        self.assertEqual(
            invoke('category', 'compose', str(FILE), 'f', 'then', 'g'),
            (0, 'f then g = fg\n', ''),
        )
        self.assertIn(
            '35 composable triples',
            invoke('category', 'report', str(FILE))[1],
        )
        self.assertIn(
            'flip then flip = keep',
            invoke(
                'category',
                'table',
                str(FILE),
                'Toggle',
            )[1],
        )
        for args in [
            ('g', 'then', 'f'),
            ('f', 'then', 'flip'),
            ('f', 'and', 'g'),
            ('bad', 'then', 'f'),
        ]:
            self.assertEqual(invoke('category', 'compose', str(FILE), *args)[0], 2)

    def test_help(self):
        """Check the category help text."""
        for op in ['report', 'table', 'compose']:
            self.assertIn(
                'usage: model category ' + op,
                invoke('category', op, '--help')[1],
            )

    def test_repl(self):
        """Inspect a category interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/category.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        for phrase in [
            'f then g = fg',
            'flip then flip = keep',
            'PROVED Chain is_a cat.VerifiedCategory',
            'flip is inverse to flip',
        ]:
            self.assertIn(phrase, out)


# !SECTION
