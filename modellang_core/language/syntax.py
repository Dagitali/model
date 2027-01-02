"""
:mod:`modellang_core.language.syntax` module.

Select the parser for each source and expose the language entry points.
"""

from __future__ import annotations

from pathlib import Path

from ..lexical import REF as REF
from ..logic import horn
from ..logic.horn import Program, legacy
from .native import compile_native as compile_native
from .native import serialize as serialize
from .records import Facts as Facts
from .records import Selection as Selection
from .records import typed_facts as typed_facts
from .results import DomainResults as DomainResults
from .serialization import append_section as append_section
from .serialization import compact as compact
from .serialization import dump_ir as dump_ir
from .source import CURRENT_HEADERS as CURRENT_HEADERS
from .source import SOURCE_VERSION as SOURCE_VERSION
from .source import Node as Node
from .source import atom as atom
from .source import atoms as atoms
from .source import document_level as document_level
from .source import fields as fields
from .source import is_legacy, normalize_newlines
from .source import parse_atom as parse_atom
from .source import source_header as source_header
from .source import source_level as source_level
from .source import tree as tree

# SECTION: EXPORTS / PACKAGE API

read_atom = horn.parse_atom

# !SECTION


# SECTION: FUNCTIONS


def parse(
    source: str,
    path: Path | None = None,
) -> Program:
    """
    Parse a MODEL ontology using its source header.

    Parameters
    ----------
    source : str
        Ontology text including its header.
    path : Path, optional
        Source location for resolving relative imports.

    Returns
    -------
    Program
        Name, ground facts, rules, and pending commands.

    Raises
    ------
    ValueError
        If syntax or linking fails.
    OSError
        If an imported file cannot be read.
    """
    source = normalize_newlines(source)
    if document_level(source) >= 3:
        from .resolution import link

        return link(source, path)
    return legacy(source) if is_legacy(source) else compile_native(source)


# !SECTION
