"""
:mod:`tests.unit.cli.test_u_arguments` module.

Check file options before opening the source.
"""

import argparse
from pathlib import Path
from typing import Self
from unittest.mock import Mock

from modellang_core.cli.arguments import (
    file_operations,
    parse_arguments,
    parse_file_arguments,
)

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
            [],
        )
        assert (args.action, args.file, args.certificate) == ('prove', '-', True)

    def test_file_operations(self: Self) -> None:
        """Keep paths and ordered operands separate across repeated parses."""
        parser = argparse.ArgumentParser()
        operations = file_operations(parser, report='show results', query='evaluate')
        query = operations['query']
        query.add_argument('terms', action='append', metavar='graph')
        query.add_argument('terms', action='extend', nargs='+', metavar='expression')
        path = 'a file.model'
        terms = ['G', 'Rain', 'given', 'Clouds']
        args = parser.parse_args(['query', path, *terms])
        assert (args.op, args.file, args.terms) == ('query', Path(path), terms)
        assert parser.parse_args(['query', path, 'H', 'Sun']).terms == ['H', 'Sun']
        assert parser.parse_args(['report', path]).terms == []

    def test_non_integer_exit(self: Self) -> None:
        """Keep the status numeric if a custom parser exits with a message."""
        parser = Mock(spec=argparse.ArgumentParser)
        parser.parse_args.side_effect = SystemExit('invalid input')
        assert parse_arguments(parser, []) == 2


# !SECTION
