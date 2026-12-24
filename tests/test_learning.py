"""
:mod:`tests.test_learning` module.

Test proposed changes to Horn theories.

Notes
-----
Exercise approval, rejection, undo and stale proposals.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from modellang_core import Repl
from modellang_core.kernel import replay
from tests.test_release import invoke

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples'
BRIDGE = [
    'A square is a rectangle.',
    'It has four equal sides.',
    'Is it also a rhombus?',
]
FACT = [
    ':rule recognize: ?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus',
    'Tile is a rectangle.',
    'Is it a rhombus?',
]


# !SECTION


# SECTION: TESTS


class LearningTests(TestCase):
    """Exercise proposed changes to Horn theories."""

    def setUp(self):
        """Prepare a fresh interactive learning session."""
        self.shell = Repl()

    def send(self, *lines):
        """
        Collect the transcript for the supplied learning commands.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured responses in turn order.
        """
        with redirect_stdout(StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_hypothetical(self):
        """Preview a hypothetical premise."""
        self.send(*BRIDGE)
        original = self.shell.source
        with patch('modellang_core.certificates.replay', wraps=replay) as verifier:
            report = self.send(':learn')
            verifier.assert_called_once()
        self.assertIn(
            '?x is_a Rectangle ∧ ?x has_a equal_side_count 4 ⇒ ?x is_a Rhombus',
            report,
        )
        self.assertEqual(original, self.shell.source)
        self.assertIn('do not establish', self.send('Why?'))
        self.assertIn('UNKNOWN', self.send('Is it a rhombus?'))

    def test_approved(self):
        """Apply an approved proposal."""
        self.send(*BRIDGE, ':learn')
        report = self.send(':approve 1', 'Why?')
        self.assertIn('ASSUMED', report)
        self.assertIn('ASSUMPTION 1', report)
        self.assertIn('PROVED', report)
        self.assertIn(
            '[ASSUMPTION 1]',
            self.send('Tile is a square.', 'Is it a rhombus?'),
        )
        self.assertNotIn('ASSUMPTION', self.send('Is it a rectangle?', 'Why?'))
        with self.assertRaises(ValueError):
            self.send(':approve 1')

    def test_ground(self):
        """Suggest a ground premise."""
        report = self.send(*FACT, ':learn')
        self.assertIn('Rule recognize needs Tile has_a equal_side_count 4', report)
        self.send(':approve 1')
        self.assertIn('ASSUMPTION 1', self.send('Why?'))
        self.assertIn('[ASSUMPTION 1]', self.send('Does Tile have four equal sides?'))
        self.assertIn('UNKNOWN', self.send('Block is a rectangle.', 'Is it a rhombus?'))

    def test_undo(self):
        """Undo an approved change."""
        self.send(*BRIDGE)
        before = self.shell.source
        self.send(':learn', ':approve 1', ':undo')
        self.assertEqual(before, self.shell.source)
        self.assertIn('UNKNOWN', self.send('Is it a rhombus?'))
        self.assertIn('No approved', self.send(':assumptions'))

    def test_rejection(self):
        """Leave the theory intact after rejection."""
        self.send(*FACT, ':learn')
        before = self.shell.source
        self.send(':reject')
        self.assertEqual(before, self.shell.source)
        with self.assertRaises(ValueError):
            self.send(':approve 1')

    def test_stale(self):
        """Detect stale proposals."""
        for change in [
            ':undo',
            ':new',
            'Tile is a square.',
            'Is every square a rectangle?',
            ':alias pupil = Student',
        ]:
            self.shell = Repl()
            self.send(*BRIDGE, ':learn', change)
            with self.assertRaises(ValueError):
                self.send(':approve 1')

    def test_invalid_number(self):
        """Reject an invalid proposal number."""
        self.send(*BRIDGE, ':learn')
        for n in ['0', '2', 'yes', '-1']:
            with self.assertRaises(ValueError):
                self.send(':approve ' + n)
        self.assertNotIn('# MODEL assumption', self.shell.source)

    def test_custom(self):
        """Evaluate a custom proposal."""
        self.send('Every square is a rectangle.', 'Is every square a polygon?')
        before = self.shell.source
        for premise in [
            '?z is_a Square ⇒ ?z is_a Polygon',
            'Tile is_a Person',
            '?x is_a Rectangle ⇒ ?z is_a Polygon',
        ]:
            with self.assertRaises(ValueError):
                self.send(':propose ' + premise)
        self.send(':propose ?z is_a Rectangle ⇒ ?z is_a Polygon')
        self.assertEqual(before, self.shell.source)
        self.assertIn('PROVED', self.send(':approve 1'))

    def test_recursive(self):
        """Handle recursive rule dependencies."""
        self.send(
            ':rule top: ?x is_a B ⇒ ?x is_a A',
            ':rule bottom: ?x is_a C ⇒ ?x is_a B',
            ':rule cycle: ?x is_a A ⇒ ?x is_a C',
            'Is Tile a A?',
            ':learn',
        )
        self.assertEqual(
            [p.statement for p in self.shell.proposals],
            ['Tile is_a B', 'Tile is_a C'],
        )
        self.send(':approve 2')
        self.assertIn('ASSUMPTION 1 · Tile is_a C', self.send('Why?'))

    def test_multiple_missing(self):
        """Identify multiple unresolved premises."""
        self.send(FACT[0], 'Is Tile a rhombus?')
        result = self.send(':learn')
        self.assertIn('Tile is_a Rectangle', result)
        self.assertIn('Tile has_a equal_side_count 4', result)
        self.assertFalse(self.shell.proposals)

    def test_no_evidence(self):
        """Handle absent supporting evidence."""
        self.send('Is Tile a circle?', ':learn')
        self.assertFalse(self.shell.proposals)
        with self.assertRaises(ValueError):
            self.send(':propose Tile is_a Circle')
        with self.assertRaises(ValueError):
            self.send(':approve 1')

    def test_multivariable(self):
        """Check rules with several variables."""
        self.send(
            ':rule ancestry: ?x parent ?y ∧ ?y parent ?z ⇒ ?x grandparent ?z',
            'Ada parent Betty',
            ':ask Ada grandparent Carl',
            ':learn',
        )
        self.assertEqual(self.shell.proposals[0].statement, 'Betty has_a parent Carl')
        self.assertIn('PROVED', self.send(':approve 1'))

    def test_reopen(self):
        """Reopen a workspace containing approved assumptions."""
        with TemporaryDirectory() as directory:
            for n, case in enumerate([BRIDGE, FACT]):
                dest = Path(directory) / f'{n}.model'
                self.shell = Repl()
                self.send(*case, ':learn', ':approve 1', ':save ' + str(dest))
                self.shell = Repl(dest)
                self.assertIn('ASSUMPTION 1', self.send(':assumptions'))
                query = ['Tile is a square.'] if n == 0 else []
                self.assertIn('[ASSUMPTION 1]', self.send(*query, 'Is Tile a rhombus?'))

    def test_unsupported(self):
        """Handle unsupported theories."""
        self.shell = Repl(D / 'analogy/ecology.model')
        self.send('Is every organism a tree?')
        with self.assertRaisesRegex(ValueError, 'positive Horn'):
            self.send(':learn')

    def test_script(self):
        """Replay a learning script."""
        code, out, err = invoke(source=(D / 'repl/learning.repl').read_text())
        self.assertEqual((code, err), (0, ''))
        self.assertIn('PROVED Tile is_a Rhombus [ASSUMPTION 1]', out)

    def test_removed_cli_help(self):
        """Check help after command removal."""
        for args in [
            ('help',),
            ('help', 'prove'),
            ('help', 'repl'),
            ('help', 'db', 'query'),
        ]:
            code, out, err = invoke(*args)
            self.assertEqual((code, out), (2, ''))
            self.assertIn('--help', err)
        self.assertNotIn('model help', invoke('--help')[1])


# !SECTION
