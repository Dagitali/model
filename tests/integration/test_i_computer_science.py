"""
:mod:`tests.integration.test_i_computer_science` module.

Test finite searches and their contracts.

Notes
-----
Check duplicate handling, preconditions and invalid execution traces.
"""

from itertools import combinations_with_replacement
from pathlib import Path
from typing import Self

import pytest

from modellang_core.certificates import checked
from modellang_core.computer_science import integers, search
from modellang_core.logic import close
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/sciences/computer_science.model'
SRC = FILE.read_text().split('prove:')[0]


# !SECTION


# SECTION: TESTS


class TestSearch:
    """Exercise finite searches and their contracts."""

    def test_exhaustive(self: Self) -> None:
        """Exhaustively check the supported search algorithms."""
        for n in range(9):
            for values in combinations_with_replacement(range(-2, 3), n):
                for target in range(-3, 4):
                    for alg in ('LinearSearch', 'BinarySearch'):
                        run = search(values, target, alg, 'A')
                        assert (run.result is None) == (target not in values)
                        if run.result is not None:
                            assert values[run.result] == target
                        assert len(run.steps) <= (
                            n if alg == 'LinearSearch' else n.bit_length()
                        )
                        for lo, hi, mid, value in run.steps:
                            assert lo <= mid < hi
                            assert value == values[mid]
                            if target in values:
                                assert target in values[lo:hi]

    def test_duplicate_policy(self: Self) -> None:
        """Check how duplicate values affect a search."""
        for alg, expected in [('LinearSearch', 0), ('BinarySearch', 2)]:
            assert search([4, 4, 4, 4], 4, alg, 'A').result == expected

    def test_precondition(self: Self) -> None:
        """Enforce search preconditions."""
        with pytest.raises(ValueError, match='nondecreasing'):
            search([5, 1], 1, 'BinarySearch', 'A')
        assert search([5, 1], 1, 'LinearSearch', 'A').result == 1

    def test_empty(self: Self) -> None:
        """Handle empty input arrays."""
        program = checked(
            SRC.replace('Unordered: [13, 5, 2, 7]', 'Unordered: []')
            .replace('LinearSearch', 'BinarySearch')
            .replace('expect: index 2', 'trace: []\n      expect: absent'),
            FILE,
        )
        proof = close(*program[1:3])[0]
        assert ('StdComputerScience.probes', 'SearchLab.Scan', '0') in proof
        assert ('isa', 'SearchLab.Scan', 'StdComputerScience.VerifiedRun') in proof

    @pytest.mark.parametrize(
        'trace, why',
        [
            ('[1, 5]', 'probe 1'),
            ('[3, 7]', 'probe 2'),
            ('[3]', 'ends before'),
            ('[3, 5, 6]', 'after termination'),
            ('[]', 'ends before'),
            ('[-1]', 'probe 1'),
        ],
    )
    def test_trace(
        self: Self,
        trace: str,
        why: str,
    ) -> None:
        """
        Verify recorded search steps.

        Parameters
        ----------
        trace, why : str
            Trace and expected diagnostic.
        """
        with pytest.raises(ValueError, match=why):
            checked(SRC.replace('[3, 5]', trace), FILE)

    def test_expected(self: Self) -> None:
        """Compare actual and expected outcomes."""
        for old, new in [
            ('index 5', 'index 1'),
            ('index 5', 'absent'),
            ('absent', 'index 0'),
            ('index 2', 'index -1'),
        ]:
            with pytest.raises(ValueError, match='expected'):
                checked(SRC.replace(old, new), FILE)

    def test_arrays(self: Self) -> None:
        """Validate named arrays."""
        assert integers('[-1, 0, +2]') == (-1, 0, 2)
        for values in ['1, 2', '[1,]', '[3.5]', '[x]', '[[]]']:
            with pytest.raises(ValueError):
                integers(values)

    @pytest.mark.parametrize(
        'old, new',
        [
            ('cs: std.computer_science', 'cs: std.si'),
            ('Lookup:', 'Primes:'),
            ('trace:', 'path:'),
            ('in Primes', 'in Unknown'),
            ('using BinarySearch', 'using MergeSort'),
            ('LinearSearch', 'BinarySearch'),
            ('arrays:', 'lists:'),
        ],
    )
    def test_bad_blocks(
        self: Self,
        old: str,
        new: str,
    ) -> None:
        """
        Reject invalid search declarations.

        Parameters
        ----------
        old, new : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            checked(SRC.replace(old, new), FILE)

    def test_reordered_sections(self: Self) -> None:
        """Allow independent sections in different orders."""
        start, tail = SRC.split('  arrays:\n')
        arrays, runs = tail.split('  searches:\n')
        program = checked(start + '  searches:\n' + runs + '  arrays:\n' + arrays, FILE)
        assert program[1].search_runs['Lookup'].result == 5

    def test_proof(self: Self) -> None:
        """Prove facts about the search run."""
        proof = close(*checked(SRC, FILE)[1:3])[0]
        for name in ['Lookup', 'Missing', 'Scan']:
            assert (
                'isa',
                'SearchLab.' + name,
                'StdComputerScience.VerifiedRun',
            ) in proof
        assert ('StdComputerScience.result_index', 'SearchLab.Lookup', '5') in proof
        assert (
            'StdComputerScience.satisfies',
            'SearchLab.Scan',
            'StdComputerScience.Nondecreasing',
        ) not in proof
        assert not any(
            p.endswith('.result_index') and x == 'SearchLab.Missing'
            for p, x, y in proof
        )

    def test_cli(self: Self) -> None:
        """Run search examples through the CLI."""
        code, out, err = invoke('computer-science', 'trace', str(FILE), 'Lookup')
        assert (code, err) == (0, '')
        assert '[4, 7) · Primes[5]' in out
        assert 'generated trace' in invoke('computer-science', 'report', str(FILE))[1]
        assert invoke('computer-science', 'trace', str(FILE), 'Bad')[0] == 2

    def test_help(self: Self) -> None:
        """Check the algorithm help text."""
        for op in ['report', 'trace']:
            assert (
                'usage: model computer-science ' + op
                in invoke('computer-science', op, '--help')[1]
            )

    def test_repl(self: Self) -> None:
        """Inspect search steps interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/computer_science.repl').read_text(),
        )
        assert (code, err) == (0, '')
        for phrase in [
            '2/3 probes',
            '3/3 probes',
            'PROVED Lookup is_a cs.VerifiedRun',
            'Lookup satisfies Precondition',
        ]:
            assert phrase in out


# !SECTION
