"""
:mod:`tests.integration.tech.test_i_computer_science` module.

Test finite searches and their contracts.

Notes
-----
Check duplicate handling, preconditions, and invalid execution traces.
"""

from collections.abc import Callable, Sequence
from itertools import combinations_with_replacement
from typing import Self

import pytest

from modellang_core.language.validation import checked
from modellang_core.logic.horn import close
from modellang_core.tech import computer_science
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import InvalidDeclarationSuite
from tests.support.repl import run_script

# SECTION: CONSTANTS


search: Callable[[Sequence[int], int, str, str], computer_science.Run] = (
    computer_science.search
)
integers: Callable[[str], tuple[int, ...]] = computer_science.integers
FILE = EXAMPLES / 'sciences/computer_science.model'
SRC = FILE.read_text(encoding='utf-8').split('prove:')[0]


# !SECTION


# SECTION: TESTS


class TestSearch:
    """Exercise finite searches and their contracts."""

    def test_arrays(self: Self) -> None:
        """Validate named arrays."""
        arrays = SRC.partition('  searches:')[0]
        facts = checked(arrays, FILE)[1]
        assert hasattr(facts, 'search_runs') and facts.search_runs == {}
        assert integers('[-1, 0, +2]') == (-1, 0, 2)
        for values in ['1, 2', '[1,]', '[3.5]', '[x]', '[[]]']:
            with pytest.raises(ValueError):
                integers(values)

    def test_cli(self: Self) -> None:
        """Run search examples through the CLI."""
        out = cli_output('computer-science', 'trace', FILE, 'Lookup')
        assert '[4, 7) · Primes[5]' in out
        assert 'generated trace' in cli_output('computer-science', 'report', FILE)
        cli_error('computer-science', 'trace', FILE, 'Bad')

    def test_duplicate_policy(self: Self) -> None:
        """Check how duplicate values affect a search."""
        for alg, expected in [('LinearSearch', 0), ('BinarySearch', 2)]:
            assert search([4, 4, 4, 4], 4, alg, 'A').result == expected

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

    def test_precondition(self: Self) -> None:
        """Enforce search preconditions."""
        with pytest.raises(ValueError, match='nondecreasing'):
            search([5, 1], 1, 'BinarySearch', 'A')
        assert search([5, 1], 1, 'LinearSearch', 'A').result == 1

    def test_proof(self: Self) -> None:
        """Prove facts about the search run."""
        proof = close(*checked(SRC, FILE)[1:3])[0]
        for name in ['Lookup', 'Missing', 'Scan']:
            assert (
                'isa',
                f'SearchLab.{name}',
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

    def test_reordered_sections(self: Self) -> None:
        """Allow independent sections in different orders."""
        start, tail = SRC.split('  arrays:\n')
        arrays, runs = tail.split('  searches:\n')
        program = checked(start + '  searches:\n' + runs + '  arrays:\n' + arrays, FILE)
        facts = program[1]
        assert hasattr(facts, 'search_runs')
        assert facts.search_runs['Lookup'].result == 5

    def test_repl(self: Self) -> None:
        """Inspect search steps interactively."""
        out = run_script('computer_science', FILE)
        for phrase in [
            '2/3 probes',
            '3/3 probes',
            'PROVED Lookup is_a cs.VerifiedRun',
            'Lookup satisfies Precondition',
        ]:
            assert phrase in out


@InvalidDeclarationSuite.cases(
    [
        ('[3, 5]', '[1, 5]', 'probe 1'),
        ('[3, 5]', '[3, 7]', 'probe 2'),
        ('[3, 5]', '[3]', 'ends before'),
        ('[3, 5]', '[3, 5, 6]', 'after termination'),
        ('[3, 5]', '[]', 'ends before'),
        ('[3, 5]', '[-1]', 'probe 1'),
        ('index 5', 'index 1', 'expected index 1, got index 5'),
        ('index 5', 'absent', 'expected absent, got index 5'),
        ('absent', 'index 0', 'expected index 0, got absent'),
        ('index 2', 'index -1', 'expected absent or index N'),
        (
            'cs: std.computer_science',
            'cs: std.si',
            'requires a direct import',
        ),
        ('Lookup:', 'Primes:', 'distinct search name'),
        ('trace:', 'path:', 'expected find'),
        ('in Primes', 'in Unknown', 'unknown array Unknown'),
        ('using BinarySearch', 'using MergeSort', 'expected INTEGER in ARRAY'),
        ('LinearSearch', 'BinarySearch', 'nondecreasing input'),
        ('arrays:', 'lists:', 'expected arrays'),
    ],
)
class TestInvalidSearchDeclarations(InvalidDeclarationSuite):
    """Reject invalid search declarations, traces, and expected outcomes."""

    example = SRC, FILE


# !SECTION
