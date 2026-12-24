"""
:mod:`tests.test_computer_science` module.

Test finite searches and their contracts.

Notes
-----
Check duplicate handling, preconditions and invalid execution traces.
"""

from itertools import combinations_with_replacement
from pathlib import Path
from unittest import TestCase

from modellang_core.certificates import checked
from modellang_core.computer_science import integers, search
from modellang_core.logic import close
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/sciences/computer_science.model'
SRC = FILE.read_text().split('prove:')[0]


# !SECTION


# SECTION: TESTS


class SearchTests(TestCase):
    """Exercise finite searches and their contracts."""

    def test_exhaustive(self):
        """Exhaustively check the supported search algorithms."""
        for n in range(9):
            for values in combinations_with_replacement(range(-2, 3), n):
                for target in range(-3, 4):
                    for alg in ('LinearSearch', 'BinarySearch'):
                        run = search(values, target, alg, 'A')
                        self.assertEqual(run.result is None, target not in values)
                        if run.result is not None:
                            self.assertEqual(values[run.result], target)
                        self.assertLessEqual(
                            len(run.steps),
                            n if alg == 'LinearSearch' else n.bit_length(),
                        )
                        for lo, hi, mid, value in run.steps:
                            self.assertTrue(lo <= mid < hi)
                            self.assertEqual(value, values[mid])
                            if target in values:
                                self.assertIn(target, values[lo:hi])

    def test_duplicate_policy(self):
        """Check how duplicate values affect a search."""
        for alg, expected in [('LinearSearch', 0), ('BinarySearch', 2)]:
            self.assertEqual(search([4, 4, 4, 4], 4, alg, 'A').result, expected)

    def test_precondition(self):
        """Enforce search preconditions."""
        with self.assertRaisesRegex(ValueError, 'nondecreasing'):
            search([5, 1], 1, 'BinarySearch', 'A')
        self.assertEqual(search([5, 1], 1, 'LinearSearch', 'A').result, 1)

    def test_empty(self):
        """Handle empty input arrays."""
        program = checked(
            SRC.replace('Unordered: [13, 5, 2, 7]', 'Unordered: []')
            .replace('LinearSearch', 'BinarySearch')
            .replace('expect: index 2', 'trace: []\n      expect: absent'),
            FILE,
        )
        proof = close(*program[1:3])[0]
        self.assertIn(('StdComputerScience.probes', 'SearchLab.Scan', '0'), proof)
        self.assertIn(
            ('isa', 'SearchLab.Scan', 'StdComputerScience.VerifiedRun'),
            proof,
        )

    def test_trace(self):
        """Verify recorded search steps."""
        for trace, why in [
            ('[1, 5]', 'probe 1'),
            ('[3, 7]', 'probe 2'),
            ('[3]', 'ends before'),
            ('[3, 5, 6]', 'after termination'),
            ('[]', 'ends before'),
            ('[-1]', 'probe 1'),
        ]:
            with self.subTest(trace=trace), self.assertRaisesRegex(ValueError, why):
                checked(SRC.replace('[3, 5]', trace), FILE)

    def test_expected(self):
        """Compare actual and expected outcomes."""
        for old, new in [
            ('index 5', 'index 1'),
            ('index 5', 'absent'),
            ('absent', 'index 0'),
            ('index 2', 'index -1'),
        ]:
            with self.assertRaisesRegex(ValueError, 'expected'):
                checked(SRC.replace(old, new), FILE)

    def test_arrays(self):
        """Validate named arrays."""
        self.assertEqual(integers('[-1, 0, +2]'), (-1, 0, 2))
        for values in ['1, 2', '[1,]', '[3.5]', '[x]', '[[]]']:
            with self.assertRaises(ValueError):
                integers(values)

    def test_bad_blocks(self):
        """Reject invalid search declarations."""
        for old, new in [
            ('cs: std.computer_science', 'cs: std.si'),
            ('Lookup:', 'Primes:'),
            ('trace:', 'path:'),
            ('in Primes', 'in Unknown'),
            ('using BinarySearch', 'using MergeSort'),
            ('LinearSearch', 'BinarySearch'),
            ('arrays:', 'lists:'),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                checked(SRC.replace(old, new), FILE)

    def test_reordered_sections(self):
        """Allow independent sections in different orders."""
        start, tail = SRC.split('  arrays:\n')
        arrays, runs = tail.split('  searches:\n')
        program = checked(start + '  searches:\n' + runs + '  arrays:\n' + arrays, FILE)
        self.assertEqual(program[1].search_runs['Lookup'].result, 5)

    def test_proof(self):
        """Prove facts about the search run."""
        proof = close(*checked(SRC, FILE)[1:3])[0]
        for name in ['Lookup', 'Missing', 'Scan']:
            self.assertIn(
                ('isa', 'SearchLab.' + name, 'StdComputerScience.VerifiedRun'),
                proof,
            )
        self.assertIn(
            ('StdComputerScience.result_index', 'SearchLab.Lookup', '5'),
            proof,
        )
        self.assertNotIn(
            (
                'StdComputerScience.satisfies',
                'SearchLab.Scan',
                'StdComputerScience.Nondecreasing',
            ),
            proof,
        )
        self.assertFalse(
            any(
                p.endswith('.result_index') and x == 'SearchLab.Missing'
                for p, x, y in proof
            ),
        )

    def test_cli(self):
        """Run search examples through the CLI."""
        code, out, err = invoke('computer-science', 'trace', str(FILE), 'Lookup')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('[4, 7) · Primes[5]', out)
        self.assertIn(
            'generated trace',
            invoke('computer-science', 'report', str(FILE))[1],
        )
        self.assertEqual(invoke('computer-science', 'trace', str(FILE), 'Bad')[0], 2)

    def test_help(self):
        """Check the algorithm help text."""
        for op in ['report', 'trace']:
            self.assertIn(
                'usage: model computer-science ' + op,
                invoke('computer-science', op, '--help')[1],
            )

    def test_repl(self):
        """Inspect search steps interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/computer_science.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        for phrase in [
            '2/3 probes',
            '3/3 probes',
            'PROVED Lookup is_a cs.VerifiedRun',
            'Lookup satisfies Precondition',
        ]:
            self.assertIn(phrase, out)


# !SECTION
