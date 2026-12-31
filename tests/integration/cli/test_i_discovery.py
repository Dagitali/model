"""
:mod:`tests.integration.cli.test_i_discovery` module.

Check discovery reports, explanations, and command failures.
"""

import json
from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output, invoke, invoke_json
from tests.support.discovery import (
    DISCOVERY_DIR,
)

# SECTION: TESTS


class TestDiscoveryCLI:
    """Check discovery reports and command failures."""

    def test_cli(self: Self) -> None:
        """Run discovery commands."""
        for action, file, status in [
            ('conjecture', 'sequences', 'SUPPORTED'),
            ('refute', 'geometry', 'REFUTED'),
        ]:
            rows = invoke_json(list, action, DISCOVERY_DIR / f'{file}.model', '--json')
            assert {row['status'] for row in rows} == {status}

    def test_compact_output(self: Self) -> None:
        """Keep default output to one line per candidate."""
        report = cli_output('discover', DISCOVERY_DIR / 'sequences.model')
        assert report.splitlines() == [
            'SUPPORTED triangular Δ^2 a(n) = 1',
            'SUPPORTED triangular a(n) = a(n-1) + (n)',
            'SUPPORTED triangular a(n) = n*(n + 1)/2',
        ]

    def test_counterexample(self: Self) -> None:
        """Explain why a recurrence fails beyond its observed samples."""
        path = EXAMPLES / 'induction/divergent.model'
        report = cli_output('refute', path, '--explain')
        assert 'Base n = 1 [PROVED]' in report
        assert 'Successor [OPEN]' in report
        witness = report.split('Counterexample ', 1)[1].splitlines()[0]
        assert json.loads(witness) == {'n': 8, 'actual': '756', 'claimed': '36'}
        assert 'Predicted next term' not in report

    def test_explanations(self: Self) -> None:
        """Distinguish predicted terms from observed counterexamples."""
        sequences = DISCOVERY_DIR / 'sequences.model'
        report = cli_output('discover', sequences, '--explain')
        assert 'Predicted next term 36' in report
        assert cli_output('refute', sequences).strip() == 'No matching discoveries.'
        report = cli_output('refute', DISCOVERY_DIR / 'geometry.model', '--explain')
        assert 'Observed support 1/2, confidence 1/2' in report
        assert 'Counterexample — Geometry.Panel' in report
        assert 'Geometry.width = 4' in report
        assert 'is a Geometry.Rectangle' in report

    def test_missing_file(self: Self) -> None:
        """Report a missing source on stderr without emitting JSON."""
        missing = DISCOVERY_DIR / 'missing.model'
        code, output, error = invoke('discover', missing, '--json')
        assert (code, output) == (1, '')
        assert 'missing.model' in error


# !SECTION
