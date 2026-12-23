"""
:mod:`tests.test_formulas` module.

Test first-order entailment and counterexamples.

Notes
-----
Include unnamed witnesses and cases where a lemma fails.
"""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core import run
from modellang_core.syntax import dump_ir, parse, serialize

# SECTION: CONSTANTS


BASE = """ontology: Logic
version: 1
classes:
  - A
  - B
individuals:
  - a
  - b
"""


# !SECTION


# SECTION: FUNCTIONS


def execute(src, path=None, check=False):
    """
    Run a formula example and capture its status and output.

    Parameters
    ----------
    src : str
        Source text to interpret.
    path : Path, optional
        Location of the source or artifact.
    check : bool, optional
        Whether to validate without executing commands.

    Returns
    -------
    tuple
        Success flag and printed output.
    """
    buf = io.StringIO()
    with redirect_stdout(buf):
        ok = run(src, path, check)
    return ok, buf.getvalue()


# !SECTION


# SECTION: TESTS


class FormalTests(unittest.TestCase):
    """Exercise first-order entailment and counterexamples."""

    def test_unnamed_witness(self):
        """Allow an unnamed existential witness."""
        path = Path('examples/logic/mentors.model')
        ok, out = execute(path.read_text())
        self.assertTrue(ok)
        self.assertIn('PROVED theorem Mentors.two_people', out)
        self.assertIn('?s\nMentors.Ada', out)

    def test_no_domain_closure(self):
        """Avoid closing the domain over named individuals."""
        ok, out = execute(
            BASE
            + 'axioms:\n  all_named: A(a) ∧ A(b)\ntheorems:\n  everyone: ∀ ?x. A(?x)',
        )
        self.assertFalse(ok)
        self.assertIn('UNKNOWN theorem', out)

    def test_outcomes_and_failed_lemma(self):
        """Preserve verdicts when a lemma fails."""
        ok, out = execute(
            BASE
            + """axioms:
  no: ¬A(a)
lemmas:
  unsupported: B(a)
theorems:
  no_leak: B(a)
  bad: A(a)
  good: ¬A(a)
""",
        )
        self.assertFalse(ok)
        self.assertIn('UNKNOWN theorem Logic.no_leak', out)
        self.assertIn('REFUTED theorem Logic.bad', out)
        self.assertIn('PROVED theorem Logic.good', out)

    def test_contradiction(self):
        """Reject contradictory premises."""
        for check in (True, False):
            with self.assertRaisesRegex(ValueError, 'inconsistent premises'):
                execute(BASE + 'axioms:\n  pos: A(a)\n  neg: not A(a)', check=check)

    def test_equality_substitution(self):
        """Substitute equals in formulas."""
        ok, _ = execute(
            BASE + 'axioms:\n  same: a = b\n  info: A(a)\ntheorems:\n  replace: A(b)',
        )
        self.assertTrue(ok)
        _, out = execute(BASE + 'theorems:\n  distinct: a != b')
        self.assertIn('UNKNOWN', out)

    def test_precedence_and_aliases(self):
        """Check operator precedence and aliases."""
        ok, _ = execute(
            BASE
            + """theorems:
  scope: forall ?x. (A(?x) implies B(?x)) iff (not A(?x) or B(?x))
  precedence: (A(a) or B(a) and A(a)) <=> A(a)
  right_assoc: A(a) -> B(a) -> A(a)
  duality: (¬∃ ?x. A(?x)) ↔ (∀ ?x. ¬A(?x))
  neq: (a ≠ b) ⇔ ¬(a = b)
""",
        )
        self.assertTrue(ok)

    def test_malformed(self):
        """Reject incomplete formulas."""
        for expr in [
            'A(?x)',
            'A(z)',
            '∀ ?x. ∃ ?x. A(?x)',
            'a = true',
            'B(a))',
            'A(a) and',
            'A(a) $ B(a)',
            'exists x. A(x)',
            'A(a,b)',
        ]:
            with self.subTest(expr=expr), self.assertRaisesRegex(ValueError, 'line'):
                parse(BASE + 'theorems:\n  bad: ' + expr)

    def test_fresh_definitions(self):
        """Check fresh definition names."""
        for expr in ['A(?x): B(?x)', 'D(?x): D(?x)', 'D(?x): A(?y)']:
            with self.assertRaises(ValueError):
                parse(BASE + 'definitions:\n  ' + expr)

    def test_defined_query(self):
        """Query a defined predicate."""
        ok, out = execute(
            BASE
            + """definitions:
  D(?x): A(?x) ∨ B(?x)
  E(?x): D(?x) ∧ ¬B(?x)
axioms:
  premise: A(a) ∧ ¬B(a)
queries:
  named:
    select: ?x
    where: ?x is_a E
""",
        )
        self.assertTrue(ok)
        self.assertIn('Logic.a\n(1 rows)', out)

    def test_imports(self):
        """Resolve imported formula symbols."""
        with TemporaryDirectory() as d:
            f = Path(d) / 'root.model'
            (f.parent / 'lib.model').write_text(
                BASE
                + """definitions:
  D(?x): A(?x) ∨ B(?x)
axioms:
  one: A(a)
lemmas:
  unproved: A(b)
""",
            )
            ok, out = execute(
                """ontology: Root
version: 1
imports:
  lib: lib.model
theorems:
  imported: lib.D(lib.a)
  unsupported: lib.A(lib.b)
""",
                f,
            )
            self.assertFalse(ok)
            self.assertIn('PROVED theorem Root.imported', out)
            self.assertIn('UNKNOWN theorem Root.unsupported', out)

    def test_old_style(self):
        """Read earlier formula syntax."""
        src = (
            BASE
            + """is_a:
  A: B
theorems:
  old:
    given: ?x is_a A
    prove: ?x is_a B
"""
        )
        for table in (True, False):
            formatted = serialize(parse(src), table)
            self.assertEqual(dump_ir(parse(src)), dump_ir(parse(formatted)))
            self.assertTrue(execute(formatted)[0])

    def test_validation_mode(self):
        """Separate validation from proving."""
        ok, out = execute(BASE + 'theorems:\n  missing: A(a)', check=True)
        self.assertTrue(ok)
        self.assertNotIn('PROVED', out)

    def test_ground_proof_and_attributes(self):
        """Check ground proofs with attributes."""
        ok, out = execute(
            BASE
            + """attributes:
  size:
    domain: A
    range: PositiveInteger
axioms:
  value: size(a, 7)
proofs:
  - a is_a A
  - a has_a size 7
""",
        )
        self.assertTrue(ok)
        self.assertEqual(out.count('PROVED'), 2)


# !SECTION
