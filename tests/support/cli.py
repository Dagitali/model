"""
:mod:`tests.support.cli` module.

Run isolated CLI calls with mocked process inputs.
"""

import io
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from modellang_core.cli import main

# SECTION: FUNCTIONS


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
