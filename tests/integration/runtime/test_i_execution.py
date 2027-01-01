"""
:mod:`tests.integration.runtime.test_i_execution` module.

Check ordered program output and aggregate exit status.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output

# SECTION: TESTS


class TestExecution:
    """Check ordered program output and aggregate exit status."""

    def test_order(self: Self) -> None:
        """Continue after a failed proof and suppress queries in proof mode."""
        source = (
            (EXAMPLES / 'negation.model')
            .read_text(encoding='utf8')
            .replace(
                'proofs:\n',
                'proofs:\n  - Tile is_a Circle\n',
            )
        )
        output = cli_output('run', '-', source=source, expected=1)
        proof = cli_output('prove', '-', source=source, expected=1)
        assert proof.index('DISPROVED Tile is a Circle') < proof.index(
            'PROVED Tile is a NonCircularSquare',
        )
        assert output == proof + 'noncircles\n?x\nTile\n(1 rows)\n'
        assert cli_output('check', '-', source=source).endswith('\nVALID\n')


# !SECTION
