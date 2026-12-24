"""
:mod:`tests.support.cli` module.

Capture MODEL execution and isolate CLI calls with mocked process inputs.
"""

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from modellang_core.cli import main, run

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
        success = run(header + source, path, check_only=check, prove_only=prove_only)
    return success, output.getvalue()


def invoke(
    *args: str,
    source: str = '',
) -> tuple[int, str, str]:
    """
    Run the CLI with controlled input and capture both streams.

    Parameters
    ----------
    *args : str
        Operands in the order supplied by the caller.
    source : str, optional
        Text supplied on standard input.

    Returns
    -------
    tuple
        Exit status, standard output and diagnostics.
    """
    out, err = io.StringIO(), io.StringIO()
    with (
        patch('sys.argv', ['model', *args]),
        patch('sys.stdin', io.StringIO(source)),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        code = main()
    return code, out.getvalue(), err.getvalue()


# !SECTION
