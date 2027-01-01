"""
:mod:`modellang_core.reasoning.binding` module.

Bind temporary requests and project distinct rows from validated programs.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ..kernel import require
from ..language.composition import merge, temporary
from ..language.validation import Prepared, prepare
from ..logic.horn import Atom, Command, Index, Rule, matches

if TYPE_CHECKING:
    from ..logic.proofs.prover import Prover

# SECTION: FUNCTIONS


def bind(
    source: str,
    kind: str,
    arg: str,
    path: Path | None,
) -> tuple[Prepared, Command]:
    """
    Bind a temporary question against a validated program.

    Parameters
    ----------
    source : str
        Current ontology contents.
    kind : str
        Question operation such as prove or select.
    arg : str
        Expression to bind.
    path : Path, optional
        Base location for resolving imports.

    Returns
    -------
    tuple
        Prepared state and its bound command.

    Raises
    ------
    ValueError
        If the temporary request cannot be resolved.
    """
    text = merge(source, temporary(source, kind, arg))
    prepared = prepare(text, path)
    commands = prepared.program[3]
    lookup = 'select' if kind == 'theorem' else kind
    items = [c for c in commands if c[0] == lookup]
    require(items, 'unsupported temporary request')
    request = items[-1]
    if kind == 'theorem' and request[0] == 'select':
        # Resolve both predicates using the loaded ontology's query binder.
        # No result rows are consulted for the universal claim.
        _, (premise, goal) = request[1]
        request = ('theorem', Rule('repl_universal', (premise,), goal))
    return prepared, request


def project(
    columns: tuple[str, ...],
    body: tuple[Atom, ...],
    index: Index,
    prover: Prover | None,
) -> list[tuple[str, ...]]:
    """
    Project unique bindings from the verified request in stable order.

    Parameters
    ----------
    columns : tuple of str
        Projection variables in requested order.
    body : tuple of Atom
        Bound conditions to match.
    index : Index
        Verified Horn index for the request.
    prover : Prover or None
        Formula solver when the ontology requires one.

    Returns
    -------
    list of tuple
        Distinct rows sorted by MODEL tokens.
    """
    rows = (
        prover.query(columns, body)
        if prover
        else {tuple(env[c] for c in columns) for env, _ in matches(body, index)}
    )
    return sorted(rows)


# !SECTION
