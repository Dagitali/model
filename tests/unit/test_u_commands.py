"""
:mod:`tests.unit.test_u_commands` module.

Test status codes and output streams for command reports.
"""

import argparse
from pathlib import Path
from typing import Self
from unittest.mock import Mock

import pytest

from modellang_core.commands import file_operations, parse_arguments, run_report

# SECTION: TESTS


class TestReport:
    """Exercise the boundary between argument parsing and report rendering."""

    @pytest.mark.parametrize('failure', [OSError, ValueError, RecursionError])
    def test_error(
        self: Self,
        failure: type[Exception],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Preserve the command name and keep standard output clean.

        Parameters
        ----------
        failure : type of Exception
            Failure raised while evaluating the request.
        capsys : pytest.CaptureFixture
            Captured terminal streams.
        """
        parser = argparse.ArgumentParser(prog='model demo')
        render = Mock(side_effect=failure('invalid input'))
        assert run_report(parser, [], render) == 2
        assert capsys.readouterr() == ('', 'model demo: invalid input\n')

    def test_evaluation_status(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Distinguish invalid calculations from invalid command syntax.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured terminal streams.
        """
        parser = argparse.ArgumentParser(prog='model demo')
        render = Mock(side_effect=ValueError('invalid quantity'))
        assert run_report(parser, [], render, error_status=1) == 1
        assert capsys.readouterr() == ('', 'model demo: invalid quantity\n')
        assert run_report(parser, ['--bad'], render, error_status=1) == 2
        render.assert_called_once()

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

    @pytest.mark.parametrize(('option', 'status'), [('--help', 0), ('--invalid', 2)])
    def test_parser_exit(
        self: Self,
        option: str,
        status: int,
    ) -> None:
        """
        Skip evaluation when the parser handles the request.

        Parameters
        ----------
        option : str
            Help request or invalid argument.
        status : int
            Expected process status.
        """
        render = Mock()
        assert run_report(argparse.ArgumentParser(), [option], render) == status
        render.assert_not_called()


# !SECTION
