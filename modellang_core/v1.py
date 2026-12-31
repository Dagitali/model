"""
:mod:`modellang_core.v1` module.

MODEL SDK v1 operations shared with the wire protocol.
"""

from pathlib import Path
from typing import cast

from .client_requests import resolve_input as _input
from .client_requests import sdk_errors, valid_expression
from .contracts import AskResult, CheckResult, InferResult, Operation, SelectResult
from .contracts import SDKError as SDKError
from .language.syntax import dump_ir, parse, serialize
from .language.validation import checked
from .logic.horn import close, verify
from .reasoning.execution import _logic, execute
from .reasoning.routing import Request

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
    text, path = _input(source, file)
    with sdk_errors(text, path):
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
        Ontology name, validity, and counts of compiled facts and rules
        before inference, including rules generated from declarations.

    Raises
    ------
    SDKError
        If input selection, file access, or MODEL validation fails.
    """
    return cast(CheckResult, _execute('check', source, file))


def ask(
    goal: str,
    *,
    source: str | None = None,
    file: str | Path | None = None,
) -> AskResult:
    """
    Check whether an atom or logical formula follows.

    Parameters
    ----------
    goal : str
        One ground atom, propositional formula, or closed first-order formula
        on a single line without comments.
    source : str, optional
        Ontology text. Supply exactly one of source and file.
    file : str or Path, optional
        UTF-8 ontology file. Resolve imports relative to its directory.

    Returns
    -------
    AskResult
        Ontology, verdict, and explanation. UNKNOWN is a valid result.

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
        Choose prove, select, or evaluate.
    expression : str
        Single claim, projection, or numeric expression.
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
        Status, method, and evidence plus applicable values or rows.

    Raises
    ------
    SDKError
        If the input, context, or selected engine is incompatible.
    """
    text, path = _input(source, file)
    return execute(Request(operation, expression, engine, world), text, path).export()


# !SECTION
