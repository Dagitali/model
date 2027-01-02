"""
:mod:`tests.unit.cli.test_u_agents` module.

Check offline discovery, structured diagnostics, and reasoning evidence.
"""

from typing import Self

from tests.support.cli import cli_output, invoke_json

# SECTION: CONSTANTS

INVALID = 'examples/logic/affirming-the-consequent.model'
VALID = 'examples/logic/modus-tollens.model'
HORN = 'examples/geometry.model'

# !SECTION


# SECTION: TESTS


class TestAgents:
    """Check the machine-readable contract separately from display text."""

    def test_discovery(self: Self) -> None:
        """Discover the current source header and inspect resolved formulas."""
        guide = invoke_json(dict, 'guide', '--json')
        assert '1' in guide['headers']
        assert 'trace' in guide['commands']
        report = invoke_json(dict, 'counterexample', '-', source=guide['sample'])
        assert report['results'][0]['status'] == 'INVALID'
        assert '--max-rows' in cli_output('guide', 'trace')
        assert 'Examples' in cli_output('guide')
        schema = invoke_json(dict, 'schema')
        description = invoke_json(dict, 'describe', INVALID)
        assert set(schema['required']) <= description.keys()
        assert description['formulas'][-1][1].endswith('.converse')

    def test_errors(self: Self) -> None:
        """Keep locations and distinguish a clean lint from malformed input."""
        bad = 'broken, "input"'
        report = invoke_json(dict, 'check', '-', '--json', source=bad, expected=2)
        assert report['diagnostics'][0]['line'] == 1
        assert cli_output('lint', HORN, '--toon').strip() == 'diagnostics[0]:'
        table = cli_output('lint', '-', '--toon', source=bad, expected=2)
        assert table.startswith('diagnostics[1]{path,line,column,code,message,source}:')
        assert 'broken,' in table

    def test_evidence(self: Self) -> None:
        """Separate consistency, counterexamples, and limited search."""
        assert invoke_json(dict, 'check', INVALID, '--json')['status'] == 'VALID'
        result = invoke_json(dict, 'counterexample', INVALID)['results'][0]
        assert result['status'] == 'INVALID'
        assert result['counterexample'] == {
            'AffirmingTheConsequent.P': False,
            'AffirmingTheConsequent.Q': True,
        }
        assert (
            'INVALID' in invoke_json(dict, 'explain', INVALID, '--json')['explanation']
        )
        trace = invoke_json(dict, 'trace', VALID)['results'][0]
        assert trace['status'] == 'VALID' and trace['steps']
        limit = invoke_json(dict, 'counterexample', VALID, '--max-rows', '2')
        assert limit['status'] == 'INCONCLUSIVE'
        assert 'results' not in limit
        assert (
            invoke_json(dict, 'counterexample', HORN, expected=2)['status'] == 'ERROR'
        )

    def test_replay(self: Self) -> None:
        """Require a matching source before accepting a bound proof."""
        proof = cli_output('trace', HORN)
        report = invoke_json(
            dict,
            'verify',
            '-',
            '--against',
            HORN,
            '--json',
            source=proof,
        )
        assert report == dict(status='VERIFIED', claims=2, against_source=True)
        assert invoke_json(dict, 'explain', HORN, '--json')['explanation']
        rejected = invoke_json(dict, 'verify', '-', '--json', source='{}', expected=2)
        assert rejected['status'] == 'ERROR'


# !SECTION
