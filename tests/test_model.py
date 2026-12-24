"""
:mod:`tests.test_model` module.

Test MODEL execution and line-oriented syntax.

Notes
-----
Cover rule scope, cyclic inference and forged proof steps.
"""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import modellang_core as model

# SECTION: FUNCTIONS


def evaluate(s):
    """
    Run period-terminated statements and capture the result.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = model.run('ontology Test.\n' + s)
    return ok, buf.getvalue()


# !SECTION


# SECTION: TESTS


class ModelTests(unittest.TestCase):
    """Exercise MODEL execution and line-oriented syntax."""

    def test_examples(self):
        """Run period-terminated examples."""
        for path in Path('examples/legacy').glob('*.model'):
            with self.subTest(path=path), redirect_stdout(io.StringIO()):
                self.assertEqual(model.run(path.read_text()), path.stem != 'unknown')

    def test_roundtrip(self):
        """Preserve facts and rules through an English round trip."""
        src = Path('examples/geometry.txt').read_text()
        a = model.encode(src, 'Geometry')
        self.assertEqual(a, Path('examples/legacy/geometry.model').read_text().strip())
        b = model.encode(model.decode(a), 'Geometry')
        self.assertEqual(model.parse(a)[1].keys(), model.parse(b)[1].keys())
        self.assertEqual(
            [r.body for r in model.parse(a)[2]],
            [r.body for r in model.parse(b)[2]],
        )
        self.assertEqual(
            [r.head for r in model.parse(a)[2]],
            [r.head for r in model.parse(b)[2]],
        )
        self.assertEqual(model.parse(a)[3], model.parse(b)[3])

    def test_fresh(self):
        """Keep separate inference runs independent."""
        self.assertFalse(
            evaluate(
                'S is a Square.\nS is a Blue.\ntheorem t: if ?x is a Square then ?x is a Blue.',
            )[0],
        )

    def test_scope(self):
        """Check variable scope in rules."""
        ok, out = evaluate(
            'theorem t: if ?x is a A then ?x is a A.\nselect ?x where ?x is a A.',
        )
        self.assertTrue(ok)
        self.assertIn('(0 rows)', out)

    def test_cycle(self):
        """Terminate inference over cycles."""
        ok, out = evaluate(
            'x is a A.\nrule a: if ?x is a A then ?x is a B.\nrule b: if ?x is a B then ?x is a A.\nprove x is a B.',
        )
        self.assertTrue(ok)
        self.assertIn('1 inferred', out)

    def test_join(self):
        """Join premises with shared bindings."""
        _, out = evaluate(
            'a has edge b.\nb has edge c.\na has edge a.\nselect ?x where ?x has edge ?x.',
        )
        self.assertIn('?x\na\n(1 rows)', out)

    def test_bad_source(self):
        """Reject malformed statements."""
        for line in [
            '?x is a X.',
            'a has isa B.',
            'select ?y where ?x is a A.',
            'rule r: if ?x is a A then ?y is a B.',
            'a is a A',
            'rule t: if a is a A then a is a B.\ntheorem t: if a is a A then a is a B.',
        ]:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, 'line '):
                evaluate(line)

    def test_reject_english(self):
        """Reject unsupported English input."""
        for s in ['It might be blue.', 'Every Dog has owner ?x.']:
            with self.assertRaises(ValueError):
                model.encode(s, 'Demo')

    def test_forged_step(self):
        """Reject a forged proof step."""
        _, facts, rules, _ = model.parse(
            'ontology T.\na is a A.\nrule r: if ?x is a A then ?x is a B.',
        )
        proof, _ = model.close(facts, rules)
        proof['isa', 'b', 'B'] = ('r', (('isa', 'a', 'A'),))
        with self.assertRaises(ValueError):
            model.verify(proof, facts, rules)

    def test_open_world(self):
        """Preserve uncertainty for unrecorded facts."""
        self.assertFalse(evaluate('a has part b.\nprove b has part a.')[0])


# !SECTION
