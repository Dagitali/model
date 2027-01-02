"""
:mod:`tests.meta.repository.test_m_benchmark` module.

Check benchmark comparisons with deterministic samples and mismatched inputs.
"""

import json
from pathlib import Path
from typing import Self

import pytest

from tools.benchmark_audiences import accepted, attempt
from tools.benchmark_sdk import compare

# SECTION: TESTS


class TestBenchmark:
    """Verify the comparison rule without timing CI machines."""

    # SECTION: FIXTURES

    @pytest.fixture
    def reports(
        self: Self,
        tmp_path: Path,
    ) -> list[tuple[Path, Path]]:
        """
        Write two pairs with overlapping timings and separated memory peaks.

        Parameters
        ----------
        tmp_path : Path
            Directory for synthetic wheel reports.

        Returns
        -------
        list of tuple
            Matched baseline and candidate reports.
        """
        pairs = []
        for index in range(2):
            paths = tmp_path / f'base{index}', tmp_path / f'candidate{index}'
            for side, path in enumerate(paths):
                elapsed = 1 + side + index
                case = {
                    'input': 'negation.model',
                    'median_ms': elapsed,
                    'samples_ms': [elapsed, elapsed, 100],
                    'peak_bytes': [100 + side] * 3,
                }
                run = {
                    'package': '0.1.1',
                    'revision': str(side),
                    'hash_seed': '0',
                    'inputs': {'negation.model': 'fixed'},
                    'results': {'parse': case},
                }
                path.write_text(json.dumps(run), encoding='utf8')
            pairs.append(paths)
        return pairs

    # !SECTION

    # SECTION: TESTS

    def test_audience_evidence(self: Self) -> None:
        """Reject an incorrect countermodel or misleading partial result."""
        assert not accepted('validate-text', 0, 'Tile\nINVALID')
        assert accepted('validate-text', 0, 'Tile\nVALID')
        assert accepted('limit', 0, dict(status='INCONCLUSIVE', max_rows=2))
        assert not accepted('limit', 0, dict(status='VALID', max_rows=2))
        assert not accepted('diagnose', 0, [dict(line=3)])
        assert not accepted(
            'witness',
            0,
            dict(
                results=[
                    dict(
                        name='Tile.converse',
                        status='INVALID',
                        counterexample={'Tile.P': True, 'Tile.Q': False},
                    ),
                ],
            ),
        )

    def test_audience_input(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Do not launch a shell or let an answer choose a local file.

        Parameters
        ----------
        tmp_path : Path
            Empty test directory.
        """
        for answer in (
            'model check /tmp/private --json',
            'model check tile.model --json && echo x',
            '"',
        ):
            report = attempt('validate', answer, tmp_path)
            assert report['outcome'] == 'outside protocol'
            assert report['process_ms'] is None

    def test_compare(
        self: Self,
        reports: list[tuple[Path, Path]],
    ) -> None:
        """
        Flag only increases beyond the observed range of process medians.

        Parameters
        ----------
        reports : list of tuple
            Matched process reports.
        """
        case = compare(reports)['results']['parse']
        assert case['samples_ms']['baseline_medians'] == [1, 2]
        assert case['samples_ms']['candidate_medians'] == [2, 3]
        assert not case['samples_ms']['investigate']
        assert case['peak_bytes']['investigate']
        assert case['peak_bytes']['change_percent'] == 1
        assert case['baseline'][0]['samples_ms'] == [1, 1, 100]

    @pytest.mark.parametrize('field', ['inputs', 'hash_seed', 'revision'])
    def test_mismatch(
        self: Self,
        reports: list[tuple[Path, Path]],
        field: str,
    ) -> None:
        """
        Reject comparisons that mix builds or measurement conditions.

        Parameters
        ----------
        reports : list of tuple
            Matched process reports.
        field : str
            Setting to change in the last candidate run.
        """
        path = reports[-1][1]
        run = json.loads(path.read_text(encoding='utf8'))
        run[field] = 'changed'
        path.write_text(json.dumps(run), encoding='utf8')
        with pytest.raises(ValueError, match='Inconsistent|Unmatched'):
            compare(reports)

    # !SECTION


# !SECTION
