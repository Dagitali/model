"""
:mod:`tests.unit.cli.test_u_reporting` module.

Test status codes and output streams for command reports.
"""

import argparse
from typing import Self
from unittest.mock import Mock

import pytest

from modellang_core.cli.reporting import run_report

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
