"""
:mod:`modellang_core.reasoning.validation` module.

Validate shared inputs and preserve source locations across reasoning clients.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import TypeGuard

from ..language.diagnostics import error

# SECTION: ERRORS


class SDKError(ValueError):
    """A request or model diagnostic with a stable machine-readable code."""

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: 'SDKError',
        code: str,
        message: str,
        **details: object,
    ) -> None:
        """
        Preserve a machine-readable failure with its context.

        Parameters
        ----------
        code : str
            Stable SDK diagnostic identifier.
        message : str
            Readable failure description.
        **details : object
            Additional fields such as source coordinates.
        """
        super().__init__(message)
        self.code = code
        self.details = details

    # !SECTION

    # SECTION: Instance Methods

    def as_dict(
        self: 'SDKError',
    ) -> dict[str, object]:
        """
        Serialize the diagnostic for the wire protocol.

        Returns
        -------
        dict
            Code, message, and available context.
        """
        return {'code': self.code, 'message': str(self), **self.details}

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


@contextmanager
def model_errors(
    text: str,
    path: Path | None,
) -> Generator[None]:
    """
    Translate a MODEL failure once while preserving structured diagnostics.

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


def read_file(
    file: str | Path,
) -> tuple[str, Path]:
    """
    Read an ontology and retain the base path for imports.

    Parameters
    ----------
    file : str or Path
        Nonempty path to a UTF-8 ontology.

    Returns
    -------
    tuple of str and Path
        Source text and the resolved path.

    Raises
    ------
    SDKError
        If the path is invalid or the source cannot be read.
    """
    if not isinstance(file, (str, Path)) or not str(file):
        raise SDKError('INVALID_PARAMS', 'file must be a nonempty path')
    try:
        path = Path(file).resolve()
        return path.read_text(encoding='utf8'), path
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        raise SDKError('FILE_ERROR', str(exc)) from exc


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
