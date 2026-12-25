"""
:mod:`modellang_core.v1` module.

MODEL SDK v1 operations shared with the wire protocol.
"""

from pathlib import Path
from typing import cast

from .contracts import AskResult, CheckResult, InferResult, Operation, SelectResult
from .contracts import SDKError as SDKError
from .diagnostics import error
from .logic import close, verify
from .reasoning import _logic, execute
from .routing import Request
from .syntax import dump_ir, parse, serialize
from .validation import checked

# SECTION: EXPORTS / PACKAGE API


__all__ = [
    'API_VERSION',
    'SDKError',
    'infer',
    'check',
    'ask',
    'select',
    'parse',
    'close',
    'verify',
    'serialize',
    'dump_ir',
]


# !SECTION


# SECTION: CONSTANTS


API_VERSION = 1


# !SECTION


# SECTION: INPUT VALIDATION


def _input(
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
        If input selection, file access or MODEL validation fails.
    """
    if (source is None) == (file is None):
        raise SDKError('INVALID_PARAMS', 'provide exactly one of source or file')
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


def _execute(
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
        One of check, ask and select.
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
        If input selection, file access or MODEL validation fails.
    """
    text, path = _input(source, file)
    if method != 'check':
        if (
            not isinstance(arg, str)
            or not arg.strip()
            or arg.splitlines() != [arg]
            or '#' in arg
        ):
            raise SDKError(
                'INVALID_PARAMS',
                'expected a single nonempty expression without comments',
            )
        arg = arg.strip()
    try:
        if method == 'check':
            name, facts, rules, _ = checked(text, path)
            return {
                'ontology': name,
                'valid': True,
                'facts': len(facts),
                'rules': len(rules),
            }
        assert arg is not None  # Non-check requests were validated above.
        return _logic(text, path, method, arg)
    except (ValueError, OSError, RecursionError) as exc:
        d = error(exc, text, path)
        raise SDKError(
            'MODEL_ERROR',
            d.message,
            line=d.line,
            column=d.column,
            path=d.path,
        ) from exc


# !SECTION


# SECTION: PUBLIC OPERATIONS


def check(
    source: str | None = None,
    *,
    file: str | Path | None = None,
) -> CheckResult:
    """
    Validate declarations and consistency without proving goals.

    Parameters
    ----------
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.

    Returns
    -------
    CheckResult
        Ontology name, validity and counts of input facts and rules.

    Raises
    ------
    SDKError
        If input selection, file access or MODEL validation fails.
    """
    return cast(CheckResult, _execute('check', source, file))


def ask(
    goal: str,
    *,
    source: str | None = None,
    file: str | Path | None = None,
) -> AskResult:
    """
    Ask a single ground question using REPL entailment.

    Parameters
    ----------
    goal : str
        One nonempty expression without comments or line breaks.
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.

    Returns
    -------
    AskResult
        Ontology, verdict and explanation. UNKNOWN is a valid result.

    Raises
    ------
    SDKError
        If the question or ontology cannot be processed.
    """
    return cast(AskResult, _execute('ask', source, file, goal))


def select(
    query: str,
    *,
    source: str | None = None,
    file: str | Path | None = None,
) -> SelectResult:
    """
    Project matching bindings in deterministic order.

    Parameters
    ----------
    query : str
        Variables and a where clause on a single line.
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.

    Returns
    -------
    SelectResult
        Column names and sorted token rows, possibly empty.

    Raises
    ------
    SDKError
        If the projection or ontology cannot be processed.
    """
    return cast(SelectResult, _execute('select', source, file, query))


def infer(
    operation: Operation,
    expression: str,
    *,
    engine: str = 'auto',
    world: str | None = None,
    source: str | None = None,
    file: str | Path | None = None,
) -> InferResult:
    """
    Route one inference request to the applicable engines.

    Parameters
    ----------
    operation : str
        Choose prove, select or evaluate.
    expression : str
        Single claim, projection or numeric expression.
    engine : str, optional
        Use auto for discovery or require a particular engine.
    world : str, optional
        Starting world for a modal proof.
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.

    Returns
    -------
    InferResult
        Status, method and evidence plus applicable values or rows.

    Raises
    ------
    SDKError
        If the input, context or selected engine is incompatible.
    """
    text, path = _input(source, file)
    return execute(Request(operation, expression, engine, world), text, path).export()


# !SECTION
