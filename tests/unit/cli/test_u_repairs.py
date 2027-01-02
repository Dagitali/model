"""
:mod:`tests.unit.cli.test_u_repairs` module.

Exercise repair command contracts on standard input.
"""

import json
from typing import Self

from tests.support.cli import cli_error, cli_output, invoke_json

# SECTION: TESTS


class TestRepairs:
    """Check stable reason identifiers and legacy compatibility."""

    def test_coordinates(self: Self) -> None:
        """Use the replacement range even when the legacy column differs."""
        text = 'ontology: T\nversion: 1\npropositions:\n  - Weather\naxioms:\n  rule: Weater'
        (row,) = invoke_json(list, 'lint', '-', '--json', source=text, expected=2)
        assert row['severity'] == 'error'
        assert row['range']['start'] == dict(line=6, column=9)
        assert row['explanation'] == cli_output('explain-error', 'E102').strip()
        toon = cli_output('lint', '-', '--toon', source=text, expected=2)
        header, values = toon.splitlines()[-2:]
        keys = header.partition('{')[2].partition('}')[0].split(',')
        fields = dict(zip(keys, json.loads('[' + values + ']'), strict=True))
        for edge in ('start', 'end'):
            for key in ('line', 'column'):
                assert fields[f'{edge}_{key}'] == row['range'][edge][key]

    def test_explain(self: Self) -> None:
        """Explain known diagnostics and reject nonexistent codes."""
        assert 'alias' in cli_output('explain-error', 'E103')
        assert 'unknown diagnostic' in cli_error('explain-error', 'E999')

    def test_formats(self: Self) -> None:
        """Keep the same suggested spelling across CLI formats."""
        source = 'ontology: Demo\nversion: 1\nclases:\n  - Mouse\n'
        (row,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert row['code'] == 'E001' and row['reason_code'] == 'E101'
        assert row['candidates'] == [dict(original='clases', replacement='classes')]
        for action in ('check', 'diagnose'):
            assert invoke_json(dict, action, '-', '--json', source=source, expected=2)[
                'diagnostics'
            ] == [row]
        toon = cli_output('lint', '-', '--toon', source=source, expected=2)
        assert (
            'repairs[1]' in toon
            and 'E101' in toon
            and row['revision'] in toon
            and 'classes' in toon
        )


# !SECTION
