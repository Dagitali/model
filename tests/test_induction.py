"""
:mod:`tests.test_induction` module.

Test induction over recurrences and constructor trees.

Notes
-----
Include claims that match the samples but fail beyond them.
"""

import contextlib
import io
import unittest
from pathlib import Path

from modellang_core import Database, discover, parse, run
from modellang_core.certificates import certificate
from modellang_core.editor import Doc
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples' / 'induction'
T = (D / 'triangular.model').read_text()
S = (D / 'squares.model').read_text()
B = (D / 'trees.model').read_text()
LATE = T.replace(
    'previous + n + 1',
    'previous + n + 1 + (n-1)*(n-2)*(n-3)*(n-4)*(n-5)*(n-6)',
)
LIST = """ontology: Lists
version: 1
structures:
  List:
    constructors:
      Nil: []
      Cons: [tail]
    measures:
      length:
        Nil: 0
        Cons: tail.length + 1
      doubled:
        Nil: 0
        Cons: tail.doubled + 2
induction:
  twice:
    structure: List
    claim: doubled = 2 * length
"""


# !SECTION


# SECTION: FUNCTIONS


def proof(s):
    """
    Extract induction proofs from the compiled schema.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    object
        Proof records from the active namespace.
    """
    schema = parse(s)[1].schema
    return schema['induction'][schema['namespace']]['proofs'][0]


# !SECTION


# SECTION: TESTS


class Induction(unittest.TestCase):
    """Exercise induction over recurrences and constructor trees."""

    def test_from_discovery(self):
        """Test a recurrence proposed by discovery."""
        self.assertEqual({r['status'] for r in discover(T)}, {'SUPPORTED'})
        rows = discover(T, prove=True)
        self.assertEqual(
            [r['kind'] for r in rows if r['status'] == 'PROVED'],
            ['polynomial'],
        )
        self.assertEqual(rows[-1]['proof'], proof(T))
        self.assertEqual(len(proof(T)['cases']), 2)

    def test_data_alone(self):
        """Keep observations separate from proof."""
        self.assertTrue(
            all(
                r['status'] == 'SUPPORTED'
                for r in discover(T.split('induction:')[0], prove=True)
            ),
        )

    def test_mismatch_after_last_sample(self):
        """Detect failure beyond the sampled terms."""
        self.assertEqual(
            proof(LATE)['counterexample'],
            dict(n=8, actual='756', claimed='36'),
        )
        self.assertEqual(discover(LATE, prove=True)[-1]['status'], 'REFUTED')

    def test_conflict(self):
        """Identify conflicting sequence claims."""
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            parse(T.replace('previous + n + 1', 'previous + n'))

    def test_base(self):
        """Verify the base case."""
        p = proof(S.replace('base: 0', 'base: 1'))
        self.assertEqual(p['status'], 'REFUTED')
        self.assertEqual(p['counterexample']['n'], 0)

    def test_closed_form(self):
        """Check a proposed closed form."""
        self.assertEqual(proof(S)['status'], 'PROVED')
        self.assertEqual(proof(S.replace(' / 6', ' / 3'))['counterexample']['n'], 1)

    def test_fractional_start_value(self):
        """Handle a fractional initial term."""
        src = (
            S.split('    start:')[0]
            + '    start: 4\n    base: 2/3\n    step: previous + 1/6\n    formula: n/6\n'
        )
        self.assertEqual(proof(src)['status'], 'PROVED')

    def test_tree(self):
        """Prove a tree invariant."""
        p = proof(B)
        self.assertEqual(p['status'], 'PROVED')
        self.assertEqual([r['case'] for r in p['cases']], ['Leaf', 'Branch'])
        for child in ('left', 'right'):
            self.assertIn(child + '.leaves', p['cases'][1]['detail'])

    def test_list(self):
        """Prove a list invariant."""
        self.assertEqual(proof(LIST)['status'], 'PROVED')
        self.assertEqual(
            proof(LIST.replace('tail.doubled + 2', 'tail.doubled + 1'))[
                'counterexample'
            ]['children'],
            ['Nil'],
        )

    def test_structure_base(self):
        """Check the initial constructor case."""
        self.assertEqual(
            proof(
                B.replace('branches + 1\n', 'branches + 2\n').replace(
                    'right.branches + 2',
                    'right.branches + 1',
                ),
            )['counterexample']['constructor'],
            'Leaf',
        )

    def test_incomplete_invariant(self):
        # The two measures remain zero but the claim alone is too weak.
        """Detect incomplete invariants."""
        s = LIST.replace('tail.length + 1', 'tail.length').replace(
            'tail.doubled + 2',
            'tail.doubled + tail.length',
        )
        self.assertEqual(proof(s)['status'], 'UNKNOWN')

    def test_structure_errors(self):
        """Reject malformed inductive structures."""
        for s in (
            B.replace('        Leaf: 1\n', ''),
            B.replace('      Leaf: []\n', ''),
            B.replace('right.leaves', 'other.leaves'),
            B.replace('[left, right]', '[left, left]'),
            B.replace('structure: Tree', 'structure: Bad'),
            B.replace('left.leaves', 'leaves'),
            B.replace('        Leaf: 1', '        Leaf: right.leaves'),
        ):
            with self.subTest(s=s), self.assertRaises(ValueError):
                parse(s)

    def test_no_unchecked_expressions(self):
        """Require validation of all expressions."""
        for formula in (
            'n/(n-1)',
            '0/0',
            'n**-1',
            'n^13',
            'n()',
            'n.__class__',
            '1.5',
            'previous',
            'unknown',
            '1 // 2',
        ):
            with self.subTest(formula=formula), self.assertRaises(ValueError):
                parse(S.split('formula:')[0] + 'formula: ' + formula + '\n')

    def test_input_errors(self):
        """Reject invalid induction inputs."""
        for s in (
            T.replace('version: 1', compatibility_header(22)),
            T.replace('start: 1', 'start: 0'),
            T.replace('sequence: triangular', 'sequence: missing'),
            S.replace('    base: 0\n', ''),
            S.replace('previous', 'previous^2'),
            S.replace('start: 0', 'start: -1'),
        ):
            with self.subTest(s=s), self.assertRaises(ValueError):
                parse(s)

    def test_no_horn_certificate(self):
        """Prevent Horn export for induction evidence."""
        with self.assertRaises(ValueError):
            certificate(parse(T))

    def test_prove_exit(self):
        """Check the proof command exit status."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertTrue(run(T, prove_only=True))
            self.assertFalse(run(LATE, prove_only=True))
        self.assertIn('Counterexample', buf.getvalue())

    def test_editor(self):
        """Expose induction results in the editor."""
        self.assertEqual(Doc(D / 'trees.model', B).proofs()[0]['status'], 'PROVED')

    def test_history(self):
        """Preserve induction results across revisions."""
        with Database(':memory:') as db:
            db.load(LATE)
            db.load(T)
            self.assertEqual(
                db.induction('Triangular', at=1)['proofs'][0]['status'],
                'REFUTED',
            )
            self.assertEqual(
                db.induction('Triangular')['proofs'][0]['status'],
                'PROVED',
            )
            self.assertEqual(
                db.query('DISCOVER ALL FROM Triangular')['rows'][-1]['proof'],
                proof(T),
            )


# !SECTION
