"""
:mod:`tests.test_negation` module.

Test explicit negation under open-world reasoning.

Notes
-----
Check contradictions separately from facts with missing evidence.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Repl
from modellang_core.certificates import certificate, checked
from modellang_core.exchange import build
from modellang_core.kernel import replay
from modellang_core.presentation import lean
from modellang_core.syntax import atom, parse, serialize
from tests.test_release import invoke

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples'
SOURCE = (D / 'negation.model').read_text()


# !SECTION


# SECTION: TESTS


class NegationTests(TestCase):
    """Exercise explicit negation under open-world reasoning."""

    def setUp(self):
        """Create a fresh interactive session for signed facts."""
        self.shell = Repl()

    def send(self, *lines):
        """
        Collect responses to the supplied statements and queries.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured interactive responses.
        """
        with redirect_stdout(StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_open_world(self):
        """Distinguish absence from explicit negation."""
        for q in ('Is Tile a circle?', 'Is Tile not a circle?'):
            self.assertIn('UNKNOWN', self.send(q))

    def test_both_directions(self):
        """Check both signs of a literal."""
        self.send('Tile is not a circle.')
        self.assertTrue(self.send('Is it a circle?').startswith('DISPROVED'))
        self.assertIn('Tile is not a circle', self.send('Why?'))
        self.assertTrue(self.send('Is it not a circle?').startswith('PROVED'))
        self.send('Tile is a square.')
        self.assertTrue(self.send('Is Tile not a square?').startswith('DISPROVED'))

    def test_property(self):
        """Negate a property assertion."""
        self.send('Tile does not have three sides.')
        self.assertIn('DISPROVED', self.send('Does it have 3 sides?'))
        self.assertTrue(self.send('Does it not have 3 sides?').startswith('PROVED'))
        self.assertIn('UNKNOWN', self.send('Does it have 4 sides?'))

    def test_alias(self):
        """Parse equivalent negation spellings."""
        self.assertEqual(atom('not Tile is_a Square'), atom('¬Tile is_a Square'))
        with self.assertRaises(ValueError):
            atom('¬¬Tile is_a Square')

    def test_rule_contradiction(self):
        """Detect a rule-derived contradiction."""
        self.send('No square is a circle.', 'Tile is a circle.')
        old = self.shell.source
        with self.assertRaisesRegex(ValueError, 'CONTRADICTION'):
            self.send('Tile is a square.')
        self.assertEqual(old, self.shell.source)
        self.assertIn('CONTRADICTION', self.send(':conflicts'))

    def test_missing_is_not_negative(self):
        """Keep missing evidence distinct from negative evidence."""
        self.send(':rule deny: ¬?x is_a Circle ⇒ ?x is_a Excluded', 'Tile is a square.')
        self.assertIn('UNKNOWN', self.send('Is Tile an excluded?'))
        self.assertIn('UNKNOWN → PROVED', self.send('Tile is not a circle.'))

    def test_counterexample(self):
        """Produce a counterexample to a signed claim."""
        self.send('No square is a circle.')
        self.assertIn('UNKNOWN', self.send('Is every square a circle?'))
        self.send('Tile is a square.')
        self.assertIn('DISPROVED', self.send('Is every square a circle?'))
        out = self.send('Why?')
        self.assertIn('Tile is a square', out)
        self.assertIn('Tile is not a circle', out)

    def test_typed(self):
        """Check signed claims against the schema."""
        self.shell = Repl(D / 'concepts/geometry.model')
        self.assertIn('DISPROVED', self.send('Is ABCD a triangle?'))
        self.assertTrue(self.send('Is ABCD not a triangle?').startswith('PROVED'))
        self.assertIn('DISPROVED', self.send('Does ABCD not have four sides?'))

    def test_learn_retract(self):
        """Learn and retract signed premises."""
        self.send(
            'No square is a circle.',
            'Is Tile not a circle?',
            ':propose Tile is_a Square',
            ':approve 1',
            'Is Tile a circle?',
        )
        self.assertIn('DISPROVED → UNKNOWN', self.send(':impact 1'))
        self.assertIn('DISPROVED → UNKNOWN', self.send(':retract 1'))
        self.assertIn('UNKNOWN → DISPROVED', self.send(':undo'))

    def test_roundtrip(self):
        """Round-trip negative statements."""
        self.send(
            'No square is a circle.',
            'Tile is a square.',
            'Tile does not have 3 sides.',
        )
        with TemporaryDirectory() as d:
            path = Path(d) / 'copy.model'
            self.send(f':save {path}', ':new', f':load {path}')
            self.assertIn('DISPROVED', self.send('Is Tile a circle?'))
        self.assertIn('¬?x is_a Circle', serialize(parse(self.shell.source)))
        self.assertIn('¬Tile has_a sides 3', serialize(parse(self.shell.source)))

    def test_certificate(self):
        """Replay a proof with negative literals."""
        payload = replay(certificate(checked(SOURCE, None)))
        self.assertIn('¬', lean(payload))
        self.assertEqual(payload['claims'][0]['goal'][0], '¬isa')

    def test_cli(self):
        """Run signed queries through the CLI."""
        code, out, err = invoke('run', '-', source=SOURCE)
        self.assertEqual((code, err), (0, ''))
        self.assertIn('Tile\n(1 rows)', out)
        code, out, err = invoke(
            'prove',
            '-',
            source=SOURCE.replace('- ¬Tile is_a Circle', '- Tile is_a Circle'),
        )
        self.assertEqual(code, 1)
        self.assertIn('DISPROVED Tile', out)

    def test_typed_property(self):
        """Type-check a negative property claim."""
        self.shell = Repl(D / 'concepts/geometry.model')
        self.send('ABCD does not have 3 sides.')
        self.assertIn('ABCD', self.send(':select ?x where ¬?x has_a sides 3'))
        with self.assertRaisesRegex(ValueError, 'RDF'):
            build(self.shell.source)

    def test_help(self):
        """Show negation help."""
        self.assertIn('DISPROVED', self.send(':help negation'))

    def test_script(self):
        """Replay the signed reasoning script."""
        code, out, err = invoke(source=(D / 'repl/negation.repl').read_text())
        self.assertEqual((code, err), (0, ''))
        self.assertIn('UNKNOWN → DISPROVED', out)

    def test_sciences(self):
        """Check negative facts in science examples."""
        for area in 'si physics chemistry biology geology meteorology astronomy computer_science'.split():
            with self.subTest(area=area):
                code, out, err = invoke(
                    'prove',
                    str(D / 'sciences' / (area + '.model')),
                )
                self.assertEqual((code, err), (0, ''), out)
                self.assertIn('PROVED goal', out)


# !SECTION
