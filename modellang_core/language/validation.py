"""
:mod:`modellang_core.language.validation` module.

Validate parsed programs before clients execute commands or export evidence.
"""

from dataclasses import dataclass
from pathlib import Path

from ..logic.horn import Atom, Index, Program, Proof, Rule, close, verify
from ..logic.proofs.prover import Prover
from .constraints import validate
from .records import Facts
from .source import normalize_newlines
from .syntax import parse

# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Prepared:
    """
    Retain the results of validation for one request.

    Attributes
    ----------
    program : Program
        Parsed source including the pending commands.
    proof : Proof
        Verified Horn derivations.
    index : Index
        Predicate index for the same closure.
    prover : Prover or None
        Consistent formula solver, scoped to this request.
    """

    program: Program
    proof: Proof
    index: Index
    prover: Prover | None


# !SECTION


# SECTION: FUNCTIONS


def checked(
    src: str,
    path: Path | None,
) -> Program:
    """
    Validate consistency and replay the derived proof.

    Parameters
    ----------
    src : str
        Ontology source.
    path : Path, optional
        Source location for import resolution.

    Returns
    -------
    Program
        Parsed program with checked assumptions.

    Raises
    ------
    ValueError
        If parsing, proof replay, or consistency checking fails.
    """
    return prepare(src, path).program


def checked_file(
    path: Path,
) -> Program:
    """
    Validate a UTF-8 ontology relative to its own directory.

    Parameters
    ----------
    path : Path
        Source file used for import resolution and diagnostics.

    Returns
    -------
    Program
        Parsed and checked ontology.
    """
    return checked(path.read_text(encoding='utf8'), path)


def prepare(
    source: str,
    path: Path | None,
) -> Prepared:
    """
    Parse and validate one file or buffer without executing its commands.

    Parameters
    ----------
    source : str
        Current source text.
    path : Path or None
        Origin for resolving imports and reporting diagnostics.

    Returns
    -------
    Prepared
        Program and evidence for this request only.
    """
    program = parse(source, path)
    _, facts, rules, _ = program
    if isinstance(facts, Facts):
        facts.original = normalize_newlines(source)
    return Prepared(program, *validate_theory(facts, rules))


def validate_theory(
    facts: dict[Atom, str],
    rules: list[Rule],
) -> tuple[Proof, Index, Prover | None]:
    """
    Check a program and retain its evidence for subsequent queries.

    Parameters
    ----------
    facts : dict
        Assertions and optional formula declarations.
    rules : list of Rule
        Horn implications for closure and first-order reasoning.

    Returns
    -------
    tuple
        Verified proof, predicate index, and an optional consistent prover.
    """
    proof, index = validated_closure(facts, rules)
    prover = None
    if 'formulas' in getattr(facts, 'schema', {}):
        prover = Prover(facts, rules)
        prover.consistent()
    return proof, index, prover


def validated_closure(
    facts: dict[Atom, str],
    rules: list[Rule],
) -> tuple[Proof, Index]:
    """
    Derive and replay Horn evidence before checking schema constraints.

    Parameters
    ----------
    facts : dict
        Ground assertions with their source labels and schema, if present.
    rules : list of Rule
        Horn implications available to the program.

    Returns
    -------
    tuple of Proof and Index
        Verified steps and the matching predicate index.
    """
    proof, index = close(facts, rules)
    verify(proof, facts, rules)
    validate(facts, proof)
    return proof, index


# !SECTION
