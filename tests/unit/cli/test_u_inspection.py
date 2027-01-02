"""
:mod:`tests.unit.cli.test_u_inspection` module.

Check offline command discovery and diagnostic boundaries.
"""

from typing import Self

from modellang_core.reasoning.routing import ENGINES
from tests.support.cli import cli_error, invoke_json

# SECTION: TESTS


class TestInspection:
    """Check offline metadata without invoking an external service."""

    def test_capabilities(self: Self) -> None:
        """List installed routing choices and implication aliases."""
        assert invoke_json(dict, 'capabilities', '--json')['engines'] == list(ENGINES)
        implication = invoke_json(dict, 'signature', 'implication', '--json')
        assert implication['inputs'] == ['Boolean', 'Boolean']
        assert implication['output'] == 'Boolean'
        assert set(implication['aliases']) == {'implies', '→', '->', '=>'}
        assert implication in invoke_json(list, 'operators')

    def test_missing(self: Self) -> None:
        """Reject unknown operators, unsupported headers, and missing files."""
        assert 'unsupported header' in cli_error('grammar', '--header', '999')
        assert 'unknown' in cli_error('signature', 'fabricated')
        assert (
            invoke_json(dict, 'map', 'missing.model', '--json', expected=2)['status']
            == 'ERROR'
        )


# !SECTION
