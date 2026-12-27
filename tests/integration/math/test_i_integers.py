"""
:mod:`tests.integration.math.test_i_integers` module.

Check exact integer evaluation and quantified proofs through the CLI.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output

# SECTION: TESTS


class TestIntegerExpressions:
    """Exercise concrete and quantified uses of integer operators."""

    def test_divisibility(self: Self) -> None:
        """Evaluate signed residues and prove integer identities."""
        lines = cli_output('run', EXAMPLES / 'algebra/divisibility.model').splitlines()
        assert 'greatest_common_factor = 12' in lines
        assert 'least_common_multiple = 720' in lines
        assert 'negative_residue = 11' in lines
        assert 'PROVED theorem Divisibility.multiples' in lines
        assert 'PROVED theorem Divisibility.parity' in lines


# !SECTION
