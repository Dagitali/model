"""
:mod:`tests.integration.cli.test_i_guide` module.

Execute both published examples for every offline guide topic.
"""

from typing import Self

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


# !SECTION
