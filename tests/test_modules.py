"""
:mod:`tests.test_modules` module.

Test module linking and declaration validation.

Notes
-----
Check duplicate names and derived constraints in linked snapshots.
"""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core import run
from modellang_core.syntax import parse
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


HEADER = 'ontology: Test\nversion: 1\n'
BASE = (
    HEADER
    + """classes:
  - Person
  - Book
  - Student
is_a:
  Student: Person
attributes:
  active:
    domain: Person
    range: Boolean
    cardinality: 1
relations:
  reads:
    domain: Person
    range: Book
    cardinality: 0..1
instances:
  Alice: Student
  B: Book
  C: Book
"""
)
VALID = (
    BASE
    + """properties:
  Alice:
    active: true
    reads: B
"""
)


# !SECTION


# SECTION: FUNCTIONS


def execute(src, path=None, check=False):
    """
    Run or check a module and capture the result.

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
    out = io.StringIO()
    with redirect_stdout(out):
        ok = run(src, path, check)
    return ok, out.getvalue()


# !SECTION


# SECTION: TESTS


class ModuleTests(unittest.TestCase):
    """Exercise module linking and declaration validation."""

    def test_gallery(self):
        """Run the module examples."""
        path = Path('examples/modules/gallery.model')
        src = path.read_text()
        _, facts, _, _ = parse(src, path)
        self.assertEqual(facts.schema['namespaces'], ['Catalog', 'Gallery', 'Geo'])
        ok, output = execute(src, path)
        self.assertTrue(ok)
        self.assertIn('Gallery.S | 4', output)
        self.assertIn('PROVED theorem Gallery.four_sides', output)

    def test_closed_snapshot(self):
        """Validate the completed inference snapshot."""
        with self.assertRaisesRegex(ValueError, 'found 0'):
            execute(BASE)
        self.assertTrue(execute(VALID)[0])

    def test_duplicates(self):
        """Handle duplicate declarations."""
        self.assertTrue(execute(VALID + 'facts:\n  - Alice reads B')[0])

    def test_derived_maximum(self):
        """Check upper bounds after inference."""
        source = VALID + 'rules:\n  second: ?x reads B ⇒ ?x reads C'
        with self.assertRaisesRegex(ValueError, 'incompatible values of Test.reads'):
            execute(source)
        with self.assertRaisesRegex(ValueError, 'found 2'):
            execute(source.replace('version: 1', compatibility_header(3)))

    def test_derived_minimum(self):
        """Check lower bounds after inference."""
        self.assertTrue(execute(BASE + 'has_a:\n  Person:\n    active: false')[0])

    def test_invalid_declarations(self):
        """Reject invalid declarations."""
        for a, b in [
            ('0..1', '3..1'),
            ('0..1', '-1'),
            ('Boolean', 'Book'),
            ('range: Book', 'range: Boolean'),
            ('Alice: Student', 'Student: Student'),
            ('reads: B', 'missing: B'),
            ('reads: B', 'reads: Book'),
            ('active: true', 'active: 1'),
            ('reads: B', 'reads: other.B'),
        ]:
            with self.subTest(b=b), self.assertRaises(ValueError):
                parse(VALID.replace(a, b))

    def test_domain_and_range(self):
        """Enforce predicate domain and range."""
        for fact, word in [('B reads C', 'domain'), ('Alice reads Alice', 'range')]:
            with self.subTest(fact=fact), self.assertRaisesRegex(ValueError, word):
                execute(VALID.replace('    reads: B', '') + 'facts:\n  - ' + fact)

    def test_rule_types(self):
        """Check rule variable types."""
        for rule in [
            '?x active ?v ⇒ ?v is_a Person',
            '?x is_a Book ⇒ ?x reads B',
            '?x is_a Student ⇒ Alice reads ?x',
        ]:
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                parse(VALID + 'rules:\n  r: ' + rule)

    def test_check_is_distinct_from_proof(self):
        """Keep validation separate from proof execution."""
        src = VALID + 'proofs:\n  - Alice reads C'
        self.assertFalse(execute(src)[0])
        self.assertIn('VALID', execute(src, check=True)[1])

    def test_positive_integer(self):
        """Enforce the positive integer type."""
        with self.assertRaisesRegex(ValueError, 'PositiveInteger'):
            parse(VALID.replace('Boolean', 'PositiveInteger').replace('true', '0'))

    def test_import_errors(self):
        """Report invalid module imports."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'main.model'
            for rel, err in [
                ('main.model', 'cycle'),
                ('missing.model', 'missing module'),
                ('../other.model', 'outside'),
            ]:
                src = HEADER + 'imports:\n  a: ' + rel
                path.write_text(src)
                with self.subTest(rel=rel), self.assertRaisesRegex(ValueError, err):
                    parse(src, path)
            with self.assertRaisesRegex(ValueError, 'file path'):
                parse(src)

    def test_namespace_collision(self):
        """Detect namespace collisions."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'main.model'
            (path.parent / 'other.model').write_text(HEADER)
            with self.assertRaisesRegex(ValueError, 'duplicate namespace'):
                parse(HEADER + 'imports:\n  a: other.model', path)

    def test_private_commands_and_same_spelling(self):
        """Keep commands and same-spelled names local to their modules."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'main.model'
            (path.parent / 'other.model').write_text(
                VALID.replace('ontology: Test', 'ontology: Other')
                + 'proofs:\n  - Alice reads C',
            )
            ok, out = execute(
                VALID + 'imports:\n  a: other.model\nproofs:\n  - a.Alice a.reads a.B',
                path,
            )
            self.assertTrue(ok)
            self.assertNotIn('UNKNOWN', out)
            self.assertIn('Other.Alice', out)


# !SECTION
