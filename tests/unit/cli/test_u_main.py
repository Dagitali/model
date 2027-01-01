"""
:mod:`tests.unit.cli.test_u_main` module.

Test command-line diagnostics and exit codes.
"""

from io import StringIO
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli import main
from modellang_core.cli.main import dispatch_registered
from tests.support.cli import cli_error, cli_output, invoke, invoke_json

# SECTION: TESTS


class TestCommandLine:
    """Exercise the command line."""

    def test_decode_help(self: Self) -> None:
        """Advertise only options accepted by the decoder."""
        status, output, error = invoke('decode', '--help')
        assert (status, error) == (0, '')
        assert '--lang' in output
        assert '--concepts' in output and '--advanced' in output
        assert '--semantic' not in output and '--vocab' not in output

    def test_dictionary(self: Self) -> None:
        """Search across modules and drill down to a source definition."""
        matches = cli_output('dictionary', 'square')
        assert 'StdAlgebra.square' in matches and 'StdGeometry.Square' in matches
        assert 'ambiguous' in cli_error('dictionary', '--define', 'square')
        assert 'geometry.model:' in cli_output(
            'dictionary',
            '--define',
            'StdGeometry.Square',
        )
        rows = invoke_json(
            list,
            'dictionary',
            '--module',
            'std.algebra',
            '--define',
            'square',
            '--json',
        )
        assert len(rows) == 1
        assert rows[0]['name'] == 'StdAlgebra.square'
        assert 'rule: ?x ↦ ?x^2' in rows[0]['declaration']
        assert invoke_json(list, 'dictionary', 'no such term', '--json') == []

    def test_explain_help(self: Self) -> None:
        """Distinguish the two explanation modes and their exit semantics."""
        output = cli_output('explain', '--help')
        assert 'LaTeX is available only for Horn proofs' in output
        assert '--max-rows applies only to propositional arguments' in output
        assert 'status 0' in output and 'INVALID' in output

    @pytest.mark.parametrize(
        'verb',
        ['understand', 'equivalent', 'discover', 'conjecture', 'refute', 'infer'],
    )
    def test_forwarding(
        self: Self,
        verb: str,
    ) -> None:
        """
        Keep flags and argument order when handing off to an adapter.

        Parameters
        ----------
        verb : str
            Shared or single-command handler to exercise.
        """
        args = [verb, '--json', '--', '-']
        with patch('modellang_core.cli.main.command_module') as load:
            handler = load.return_value.command
            handler.return_value = 2
            assert dispatch_registered(args) == 2
            load.assert_called_once_with(verb)
            handler.assert_called_once_with(args[1:] if verb == 'infer' else args)

    def test_modal_timeout(self: Self) -> None:
        """Keep the solver's explanation when a proof is inconclusive."""
        source = (
            'ontology: Weather\nversion: 1\nmodal:\n  system: S4\n  actual: Here\n'
            'worlds:\n  Here:\n    facts: [Rain]\naccessibility:\n  Here: [Here]\n'
            'prove:\n  Here:\n    - necessarily Rain\n'
        )
        with patch(
            'modellang_core.logic.modal.Checker.check',
            return_value={'status': 'UNKNOWN', 'reason': 'timeout'},
        ):
            output = cli_output('prove', '-', source=source, expected=1)
        assert 'UNKNOWN' in output
        assert '  timeout' in output.splitlines()

    def test_nesting_limit(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report a nesting error without exposing a traceback.

        Parameters
        ----------
        capsys : pytest.CaptureFixture
            Captured parser diagnostics.
        """
        with (
            patch(
                'modellang_core.language.validation.parse',
                side_effect=RecursionError,
            ),
            patch('sys.stdin', StringIO()),
        ):
            assert main(['check', '-']) == 2
        assert 'nesting exceeds supported depth' in capsys.readouterr().err

    def test_unknown_help_command(self: Self) -> None:
        """Direct unsupported help requests to the documented option."""
        status, output, error = invoke('help')
        assert (status, output) == (2, '')
        assert 'model --help' in error


# !SECTION
