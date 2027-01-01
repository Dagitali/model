"""
:mod:`modellang_core.client_requests` module.

Resolve inference inputs and preserve SDK diagnostic fields across clients.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeGuard

from .contracts import SDKError
from .language.diagnostics import error

# SECTION: FUNCTIONS


def resolve_input(
    source: str | None,
    file: str | Path | None,
) -> tuple[str, Path | None]:
    """
    Resolve a single ontology input.

    Parameters
    ----------
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.

    Returns
    -------
    tuple
        Source text and its resolved path, if available.

    Raises
    ------
    SDKError
        If input selection, file access, or MODEL validation fails.
    """
    if (source is None) == (file is None):
        raise SDKError(
            'INVALID_PARAMS',
            'provide exactly one of source or file',
        )
    if file is not None:
        if not isinstance(file, (str, Path)) or not str(file):
            raise SDKError('INVALID_PARAMS', 'file must be a nonempty path')
        try:
            path = Path(file).resolve()
            return path.read_text(encoding='utf8'), path
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            raise SDKError('FILE_ERROR', str(exc)) from exc
    if not isinstance(source, str):
        raise SDKError('INVALID_PARAMS', 'source must be a string')
    return source, None


@contextmanager
def sdk_errors(
    text: str,
    path: Path | None,
) -> Generator[None]:
    """
    Translate a MODEL failure once while preserving existing SDK errors.

    Parameters
    ----------
    text : str
        Current source, including unsaved content.
    path : Path or None
        Origin for diagnostics unless an imported source overrides it.

    Yields
    ------
    None
        Execute the request in its original scope.

    Raises
    ------
    SDKError
        Structured request failure or located model error.
    """
    try:
        yield
    except SDKError:
        raise
    except (ValueError, OSError, RecursionError) as exc:
        d = error(exc, text, path)
        raise SDKError(
            'MODEL_ERROR',
            d.message,
            line=d.line,
            column=d.column,
            path=d.path,
        ) from exc


def valid_expression(
    value: object,
) -> TypeGuard[str]:
    """
    Recognize a single nonblank expression without a comment.

    Parameters
    ----------
    value : object
        Argument received from a client.

    Returns
    -------
    bool
        Whether the value is valid for question and inference requests.
    """
    return (
        isinstance(value, str)
        and bool(value.strip())
        and value.splitlines() == [value]
        and '#' not in value
    )


# !SECTION
