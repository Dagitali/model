"""
:mod:`tests.integration.math.test_i_symbolic` module.

Check symbolic constraints through declaration binding and proof execution.
"""

from typing import Self

from tests.support.cli import cli_error, cli_output

# SECTION: TESTS


class TestSymbolicConstraints:
    """Exercise integer constraints in a shared namespace."""

    source = (
        'ontology: Example\nversion: 1\nconstraints:\n  ax: 4 ∣ x\ngoals:\n  target: '
    )

    def test_conflicting_type(self: Self) -> None:
        """Locate a Boolean use of a declared integer."""
        error = cli_error('prove', '-', source=self.source + 'x')
        assert '<stdin>:6:3: E001 line 6: conflicting type for x' in error

    def test_even(self: Self) -> None:
        """Use divisibility as support for a parity proof."""
        output = cli_output('prove', '-', source=self.source + 'Even(x)')
        assert 'PROVED theorem Example.target' in output
        assert 'support: axiom Example.ax' in output

    def test_unknown_sign(self: Self) -> None:
        """Leave the sign undecided when only divisibility is known."""
        output = cli_output('prove', '-', source=self.source + 'x > 0', expected=1)
        assert 'UNKNOWN theorem Example.target' in output


# !SECTION
