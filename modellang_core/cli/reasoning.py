"""
:mod:`modellang_core.cli.reasoning` module.

Run inference against a file or standard input.
"""

import sys
from functools import partial
from pathlib import Path

from ..client_requests import resolve_input
from ..contracts import SDKError
from ..interactive.inference import inference_parser, report
from .arguments import parse_arguments

# SECTION: PROTECTED FUNCTIONS


def _read(
    file: str,
) -> tuple[str, Path | None]:
    """
    Read the selected file or standard input.

    Parameters
    ----------
    file : str
        Source path or a dash for standard input.

    Returns
    -------
    tuple of str and Path or None
        Source text and optional base path for imports.

    Raises
    ------
    SDKError
        If the source cannot be read or decoded.
    """
    if file != '-':
        return resolve_input(None, file)
    try:
        return sys.stdin.read(), None
    except (OSError, ValueError) as exc:
        raise SDKError('FILE_ERROR', str(exc)) from exc


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run inference on a file or standard input.

    Parameters
    ----------
    argv : list of str
        Arguments after the infer command.

    Returns
    -------
    int
        Zero for success, one for an unproved claim, or two for errors.
    """
    args = parse_arguments(inference_parser(argv, interactive=False), argv)
    if isinstance(args, int):
        return args
    return report(args, partial(_read, args.file))


# !SECTION
