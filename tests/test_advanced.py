"""
:mod:`tests.test_advanced` module.

Test controlled English translation and entailment.

Notes
-----
Keep goals separate from premises when checking scope and ambiguity.
"""

import json
from pathlib import Path
from unittest import TestCase

from modellang_core import Database, compile_passage, decode_passage, equivalent, parse
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path('examples/advanced')


# !SECTION


# SECTION: FIXTURES


def source(text):
    """
    Compile a controlled passage to native MODEL source.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    str
        Generated MODEL source.
    """
    return compile_passage(text)['model']


# !SECTION


# SECTION: TESTS


class AdvancedTests(TestCase):
    """Exercise controlled English translation and entailment."""

    def test_canonical(self):
        """Check canonical rendering of English claims."""
        statements = [
            'Every square is a rectangle.',
            'All squares are rectangles.',
            'A square is a kind of rectangle.',
            'If something is a square, then it is a rectangle.',
        ]
        self.assertEqual(len(set(map(source, statements))), 1)
        self.assertEqual(source(' '.join(statements)), source(statements[0]))

    def test_goal_not_premise(self):
        """Keep goals out of the premises."""
        s = source('Ada is a human. Prove that Ada is mortal.')
        self.assertEqual(invoke('prove', '-', source=s)[0], 1)
        self.assertNotIn('Example.Mortal', [a[2] for a in parse(s)[1]])

    def test_context(self):
        """Preserve the scope of contextual statements."""
        report = compile_passage((ROOT / 'socrates.txt').read_text())
        self.assertEqual(
            [r['status'] for r in report['records']],
            ['explicit', 'contextual', 'explicit', 'tentative', 'goal'],
        )
        self.assertEqual(report['records'][1]['referent'], 'Socrates')
        self.assertEqual(report['derived'][0]['atom'][2], 'Example.Mortal')
        self.assertEqual(invoke('prove', '-', source=report['model'])[0], 0)

    def test_ambiguity(self):
        """Check how ambiguous sentences are handled."""
        for s in (
            'He is mortal.',
            'Ada is a human. Bea is a human. She is mortal.',
            'Ada is human. Bea might be human. She is mortal.',
            'Someone is mortal.',
        ):
            code, out, err = invoke('understand', '-', source=s)
            self.assertEqual((code, out), (2, ''))
            self.assertIn('clarification required', err)

    def test_tentative(self):
        """Preserve tentative claims."""
        with Database(':memory:') as db:
            db.load(source('Ada is human. She is probably a poet.'))
            self.assertEqual(
                db.query('SELECT ?x FROM Example WHERE ?x is_a Poet')['rows'],
                [],
            )
            self.assertTrue(db.export('Example', fmt='json')['ir']['uncertain'])

    def test_quantifiers(self):
        """Verify quantifier scope."""
        for left, right in [
            ('Every A is B.', 'Not every A is B.'),
            ('No A is B.', 'Some B is A.'),
            ('Ada is a student.', 'Ada is not a student.'),
        ]:
            self.assertEqual(equivalent(left, right)['result'], 'CONTRADICTORY')
        self.assertEqual(
            equivalent('Every A is B.', 'No A is B.')['result'],
            'INDEPENDENT',
        )
        self.assertEqual(
            equivalent('Every A is B.', 'Some A is B.')['result'],
            'INDEPENDENT',
        )

    def test_implication_order(self):
        """Preserve the direction of implications."""
        self.assertEqual(source('A if B.'), source('B only if A.'))
        self.assertEqual(equivalent('A if B.', 'A only if B.')['result'], 'INDEPENDENT')
        self.assertEqual(
            equivalent('A if and only if B.', 'A only if B. B only if A.')['result'],
            'EQUIVALENT',
        )
        self.assertEqual(
            equivalent('Something is A if it is B.', 'Every B is A.')['result'],
            'EQUIVALENT',
        )

    def test_xor(self):
        """Check exclusive disjunction."""
        strong, weak = 'Either A or B, but not both.', 'Either A or B.'
        r = equivalent(strong, weak)
        self.assertEqual(r['result'], 'IMPLIES')
        self.assertEqual(r['checks']['left_without_right']['status'], 'unsat')
        self.assertIn('True', r['checks']['right_without_left']['witness'])
        self.assertEqual(equivalent(weak, strong)['result'], 'IMPLIED_BY')

    def test_math(self):
        """Translate mathematical statements."""
        for a, b in [
            ('x is an even integer.', 'x is divisible by 2.'),
            ('x belongs to A.', 'x is an element of A.'),
            ('x is greater than y.', 'y is less than x.'),
            ('3 divides x.', 'x is divisible by 3.'),
        ]:
            self.assertEqual(equivalent(a, b)['result'], 'EQUIVALENT')
        self.assertEqual(
            equivalent('x is divisible by 6.', 'x is divisible by 3.')['result'],
            'IMPLIES',
        )

    def test_unknown(self):
        """Preserve an inconclusive verdict."""
        for a, b in [
            ('x belongs to A.', 'A is greater than x.'),
            ('It is red.', 'A.'),
            ('Ada may be a poet.', 'Ada is a poet.'),
            ('A. Not A.', 'B.'),
            ('Prove that A.', 'A.'),
            ('Unsupported syntax.', 'A.'),
        ]:
            result = equivalent(a, b)
            self.assertEqual(result['result'], 'UNKNOWN')
            self.assertIn('reason', result)

    def test_inconsistent(self):
        """Detect inconsistent statements."""
        for sample in [
            'No A is B. Some A is B.',
            'x is greater than y. y is greater than x.',
            'x belongs to A. A is a prime number.',
            'x is divisible by 0.',
            '9 is a prime number.',
        ]:
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                source(sample)

    def test_roundtrip(self):
        """Round-trip controlled statements through MODEL."""
        for sample in [
            'Something is a human if and only if it is a person.',
            'Ada is either a poet or a pilot, but not both.',
            'Ada is not a poet. Ada might be a pilot.',
            'Either A or B. A if B. A and B.',
            'All people are humans. Prove that every person is a human.',
            'Not A. Either A or B, but not both.',
        ]:
            s = source(sample)
            self.assertEqual(source(decode_passage(s)), s)

    def test_examples(self):
        """Compile the advanced English examples."""
        for p in ROOT.glob('*.model'):
            s = p.read_text()
            self.assertEqual(source(p.with_suffix('.txt').read_text()), s.strip())
            for action in ('roundtrip', 'prove', 'lint'):
                code, _, err = invoke(action, str(p))
                self.assertEqual(code, 0, err)

    def test_cli(self):
        """Exercise passage commands through the CLI."""
        code, out, _ = invoke(
            'equivalent',
            str(ROOT / 'weak.txt'),
            str(ROOT / 'strong.txt'),
        )
        self.assertEqual((code, json.loads(out)['result']), (0, 'IMPLIED_BY'))
        s = 'Every square is a rectangle.'
        report = json.loads(invoke('understand', '-', '--report', source=s)[1])
        self.assertEqual(
            invoke('encode', '--advanced', '-', source=s)[1].strip(),
            report['model'],
        )

    def test_version_gate(self):
        """Enforce the language requirements for advanced statements."""
        with self.assertRaises(ValueError):
            parse(
                source('A only if B.').replace('version: 1', compatibility_header(17)),
            )


# !SECTION
