"""
:mod:`tests.integration.cli.test_i_agents` module.

Exercise local reasoning workflows through the CLI.
"""

from typing import Self

from tests.support.cli import cli_output, invoke_json

# SECTION: TESTS


class TestAgentWorkflow:
    """Bind evidence to the checked source."""

    def test_replay_against_changed_source(self: Self) -> None:
        """Detect a different ontology even when its premises are valid."""
        trace = cli_output('trace', 'examples/geometry.model')
        rejected = invoke_json(
            dict,
            'verify',
            '-',
            '--against',
            'examples/logic/modus-tollens.model',
            '--json',
            source=trace,
            expected=2,
        )
        assert rejected['status'] == 'ERROR'
        assert rejected['diagnostics']

    def test_independent_goals(self: Self) -> None:
        """A false converse cannot become a premise for the next goal."""
        source = """ontology: Independent
version: 1

propositions:
  - P
  - Q
axioms:
  implication: P → Q
  observed: Q
theorems:
  converse: P
  observedAgain: Q
"""
        evidence = invoke_json(dict, 'trace', '-', source=source)
        first, second = evidence['results']
        assert first['status'] == 'INVALID'
        assert second['status'] == 'VALID'
        assert second['satisfying'] == 2


# !SECTION
