"""
:mod:`modellang_core.v1` module.

MODEL SDK v1 operations shared with the wire protocol.
"""

from pathlib import Path
from typing import cast

from .language.syntax import dump_ir, parse, serialize
from .logic.horn import close, verify
from .reasoning.execution import execute
from .reasoning.routing import Request
from .sdk.contracts import AskResult, CheckResult, InferResult, Operation, SelectResult
from .sdk.contracts import SDKError as SDKError
from .sdk.requests import execute_request, resolve_input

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
    return cast(CheckResult, execute_request('check', source, file))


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
    return cast(AskResult, execute_request('ask', source, file, goal))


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
    return cast(SelectResult, execute_request('select', source, file, query))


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
    text, path = resolve_input(source, file)
    return execute(Request(operation, expression, engine, world), text, path).export()


# !SECTION
