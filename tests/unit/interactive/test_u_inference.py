"""
:mod:`tests.unit.interactive.test_u_inference` module.

Check inference operands for shell and file requests.
"""

from typing import Self

from modellang_core.interactive.inference import inference_parser

# SECTION: TESTS


class TestInference:
    """Keep the expression intact when the shell provides the program."""

    def test_operands(self: Self) -> None:
        """Require a file only for the standalone command."""
        query = ['Tile', 'is_a', 'Square']
        shell = inference_parser([], interactive=True)
        terminal = inference_parser([], interactive=False)
        assert shell.parse_args(['prove', *query]).expression == query
        args = terminal.parse_args(['prove', 'tiles.model', *query])
        assert (args.file, args.expression) == ('tiles.model', query)


# !SECTION
