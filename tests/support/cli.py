"""
:mod:`tests.support.cli` module.

Capture MODEL execution and isolate CLI calls with mocked process inputs.
"""

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, TypeVar
from unittest.mock import patch

from modellang_core.cli import main, run

# SECTION: TYPE VARIABLES


T = TypeVar('T', dict[str, Any], list[Any])


# !SECTION


# SECTION: FUNCTIONS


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
        Ontology prefix for algebra, math or line-oriented examples.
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
        Exit status, standard output and diagnostics, including help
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
) -> T:
    """
    Require a successful CLI call with a single JSON result.

    Parameters
    ----------
    container : type
        Expected JSON object or array type.
    *args : str or Path
        Command and operands.
    source : str, optional
        Standard input for the command.

    Returns
    -------
    T
        Decoded result after checking status, diagnostics and shape.
    """
    status, output, error = invoke(*args, source=source)
    assert (status, error) == (0, ''), (args, error, output)
    result = json.loads(output)
    assert isinstance(result, container), result
    return result


# !SECTION
