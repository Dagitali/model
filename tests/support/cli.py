"""
:mod:`tests.support.cli` module.

Capture MODEL execution and isolate CLI calls with mocked process inputs.
"""

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

from modellang_core.cli import main
from modellang_core.execution import run

# SECTION: FUNCTIONS


def cli_error(
    *args: str | Path,
    source: str = '',
) -> str:
    """
    Require a command to reject its input with exit status two.

    Parameters
    ----------
    *args : str or Path
        Operands in the order supplied by the caller.
    source : str, optional
        Standard input for the command.

    Returns
    -------
    str
        Diagnostic from the rejected command.
    """
    status, output, error = invoke(*args, source=source)
    assert status == 2 and error, (args, status, output, error)
    return error


def cli_output(
    *args: str | Path,
    source: str = '',
    expected: int = 0,
) -> str:
    """
    Check the exit status and require an empty diagnostic stream.

    Parameters
    ----------
    *args : str or Path
        Operands in the order supplied by the caller.
    source : str, optional
        Standard input for the command.
    expected : int, optional
        Expected exit status, including nonzero proof or lint outcomes.

    Returns
    -------
    str
        Standard output of the command.
    """
    status, output, error = invoke(*args, source=source)
    assert (status, error) == (expected, ''), (args, status, error, output)
    return output


def execute(
    source: str,
    path: Path | None = None,
    *,
    header: str = '',
    check: bool = False,
    prove_only: bool = False,
) -> tuple[bool, str]:
    """
    Run or validate native or period-terminated MODEL source.

    Parameters
    ----------
    source : str
        Complete ontology or declarations to append to a shared header.
    path : Path, optional
        Source location for resolving relative imports.
    header : str, optional
        Ontology prefix for algebra, math, or line-oriented examples.
    check : bool, optional
        Validate without executing commands.
    prove_only : bool, optional
        Restrict execution to proof commands.

    Returns
    -------
    tuple
        Success flag and output printed by this call alone.
    """
    with redirect_stdout(io.StringIO()) as output:
        success = run(
            header + source,
            path,
            check_only=check,
            prove_only=prove_only,
        )
    return success, output.getvalue()


def invoke(
    *args: str | Path,
    source: str = '',
) -> tuple[int, str, str]:
    """
    Run the CLI with controlled input and capture both streams.

    Parameters
    ----------
    *args : str or Path
        Ordered command operands, including proof and workspace paths.
    source : str, optional
        Text supplied on standard input.

    Returns
    -------
    tuple
        Exit status, standard output, and diagnostics, including help
        printed by commands that exit through the argument parser.

    Raises
    ------
    SystemExit
        If the argument parser exits with an error.
    """
    out, err = io.StringIO(), io.StringIO()
    with (
        patch('sys.argv', ['model', *map(str, args)]),
        patch('sys.stdin', io.StringIO(source)),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        try:
            code = main()
        except SystemExit as exit_status:
            if exit_status.code != 0:
                raise
            code = 0
    return code, out.getvalue(), err.getvalue()


def invoke_json[T: (dict[str, Any], list[Any])](
    container: type[T],
    *args: str | Path,
    source: str = '',
    expected: int = 0,
) -> T:
    """
    Check the CLI status and decode a single JSON result.

    Parameters
    ----------
    container : type
        Expected JSON object or array type.
    *args : str or Path
        Command and operands.
    source : str, optional
        Standard input for the command.
    expected : int, optional
        Expected exit status, including nonzero proof or lint outcomes.

    Returns
    -------
    T
        Decoded result after checking status, diagnostics, and shape.
    """
    result = json.loads(cli_output(*args, source=source, expected=expected))
    assert isinstance(result, container), result
    return result


# !SECTION
