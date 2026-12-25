"""
:mod:`modellang_core.validation` module.

Validate parsed programs before clients execute commands or export evidence.
"""

from pathlib import Path

from .logic import Atom, Index, Program, Proof, Rule, close, verify
from .modules import validate
from .prover import Prover
from .syntax import Facts, parse

# SECTION: FUNCTIONS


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
        Verified proof, predicate index and an optional consistent prover.
    """
    proof, index = validated_closure(facts, rules)
    prover = None
    if 'formulas' in getattr(facts, 'schema', {}):
        prover = Prover(facts, rules)
        prover.consistent()
    return proof, index, prover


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
        If parsing, proof replay or consistency checking fails.
    """
    program = parse(src, path)
    _, facts, rules, _ = program
    if isinstance(facts, Facts):
        facts.original = src
    validate_theory(facts, rules)
    return program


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


# !SECTION
