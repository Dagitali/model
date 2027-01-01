"""
:mod:`modellang_core.sdk.requests` module.

Validate SDK inputs and execute consistency checks and logical queries.
"""

from pathlib import Path

from ..language.validation import checked
from ..reasoning.execution import _logic
from ..reasoning.validation import model_errors, read_file, valid_expression
from .contracts import AskResult, CheckResult, SDKError, SelectResult

# SECTION: FUNCTIONS


def execute_request(
    method: str,
    source: str | None,
    file: str | Path | None,
    arg: str | None = None,
) -> CheckResult | AskResult | SelectResult:
    """
    Translate model failures to SDK diagnostics.

    Parameters
    ----------
    method : str
        One of check, ask, and select.
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.
    arg : str, optional
        Question or projection for the selected method.

    Returns
    -------
    CheckResult or AskResult or SelectResult
        The response payload without a transport envelope.

    Raises
    ------
    SDKError
        If input selection, file access, or MODEL validation fails.
    """
    text, path = resolve_input(source, file)
    with model_errors(text, path):
        if method == 'check':
            name, facts, rules, _ = checked(text, path)
            return {
                'ontology': name,
                'valid': True,
                'facts': len(facts),
                'rules': len(rules),
            }
        if not valid_expression(arg):
            raise SDKError(
                'INVALID_PARAMS',
                'expected a single nonempty expression without comments',
            )
        return _logic(text, path, method, arg.strip())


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
        return read_file(file)
    if not isinstance(source, str):
        raise SDKError('INVALID_PARAMS', 'source must be a string')
    return source, None


# !SECTION
