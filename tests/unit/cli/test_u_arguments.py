"""
:mod:`tests.unit.cli.test_u_arguments` module.

Check file options before opening the source.
"""

from typing import Self

from modellang_core.cli.arguments import parse_file_arguments

# SECTION: TESTS


class TestArguments:
    """Check file options before opening the source."""

    def test_certificate(self: Self) -> None:
        """Keep a certificate request attached to its proof input."""
        _, args = parse_file_arguments(
            ['prove', '-', '--certificate'],
            'MODEL',
            'Test',
            (),
        )
        assert (args.action, args.file, args.certificate) == ('prove', '-', True)


# !SECTION
