"""
:mod:`tests.integration.cli.test_i_guide` module.

Execute both published examples for every offline guide topic.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli.guide import TOPICS
from tests.support.cli import cli_output, invoke_json

# SECTION: TESTS


class TestGuide:
    """Compare actual CLI results with the text and JSON guides."""

    @pytest.mark.parametrize('name', TOPICS)
    def test_examples(
        self: Self,
        name: str,
    ) -> None:
        """
        Check the published source, command, exit status, and verdict.

        Parameters
        ----------
        name : str
            Guide topic under review.
        """
        text = cli_output('guide', name)
        record = invoke_json(dict, 'guide', name, '--json')
        assert record['grammar'] in text and record['semantics'] in text
        assert record['common_mistake'] in text
        assert len(record['examples']) == 2
        for example, code in zip(record['examples'], (0, 2), strict=True):
            cmd = example['command']
            source = example['source']
            assert cmd == 'model check - --json'
            actual = invoke_json(dict, *cmd.split()[1:], source=source, expected=code)
            assert example['expected'] == dict(status=actual['status'], exit_code=code)
            assert f'{cmd}\n{source}Expected {actual['status']} exit {code}' in text
            if code:
                assert actual['diagnostics'][0]['code'] == 'E001'

    def test_mismatch(self: Self) -> None:
        """Report an unexpected acceptance as a failed exercise."""
        with patch('modellang_core.cli.agents.prepare'):
            result = invoke_json(dict, 'guide', 'logic', '--run', '--json', expected=1)
        assert not result['passed']
        assert not result['results'][1]['matched']

    def test_run(self: Self) -> None:
        """Check both outcomes and the short spelling for implication."""
        overview = cli_output('--help')
        assert 'model check FILE --json' in overview
        assert 'model prove FILE' in overview
        result = invoke_json(dict, 'guide', '--run', '--json')
        assert result['passed'] and len(result['results']) == 2 * len(TOPICS)
        for row in result['results']:
            assert row['matched'] and row['actual'] == row['expected']
            assert bool(row['diagnostic']) == (row['actual']['exit_code'] == 2)
        assert cli_output('guide', 'implication') == cli_output('guide', 'logic')
        assert cli_output('guide', 'logic', '--run').count('PASS') == 2


# !SECTION
