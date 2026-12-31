"""
:mod:`tests.unit.cli.test_u_reasoning` module.

Check JSON framing for inference diagnostics.
"""

import json
from typing import Self

from tests.support.cli import invoke

# SECTION: TESTS


class TestReasoning:
    """Check JSON framing for inference diagnostics."""

    def test_missing_expression(self: Self) -> None:
        """Write a single structured usage diagnostic to standard error."""
        code, output, error = invoke('infer', 'prove', '-', '--json')
        assert (code, output) == (2, '')
        assert json.loads(error)['error']['code'] == 'INVALID_PARAMS'


# !SECTION
