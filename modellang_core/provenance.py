"""
:mod:`modellang_core.provenance` module.

Describe source identity for certificate locks and database snapshots.

Notes
-----
Read the existing import graph without resolving or reopening source files.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from typing import TYPE_CHECKING, Any

from .language.records import Facts, typed_facts
from .language.source import SOURCE_VERSION, source_header
from .logic.horn import Atom, Program

if TYPE_CHECKING:
    from .language.records import Module

# SECTION: FUNCTIONS


def _walk(
    entry: Module,
) -> Iterator[tuple[Module, dict[str, str]]]:
    """
    Visit namespaces once in declaration order, depth first.

    Parameters
    ----------
    entry : Module
        Root of a linked ontology.

    Yields
    ------
    tuple
        Module and its local aliases mapped to dependency namespaces.
    """
    seen: set[str] = set()
    pending = [entry]
    while pending:
        module = pending.pop()
        if module.namespace in seen:
            continue
        seen.add(module.namespace)
        yield module, {key: dep.namespace for key, dep in module.imports.items()}
        pending.extend(reversed(module.imports.values()))


def manifest(
    program: Program,
) -> dict[str, Any]:
    """
    Build a manifest of module versions, hashes, and imports.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    dict
        Entry identity and source hashes for the import graph.
    """
    entry = getattr(program[1], 'module', None)
    if not entry:
        name, facts, _, _ = program
        facts = typed_facts(
            facts,
            'use a native MODEL file with an ontology: header',
            'original',
        )
        header = source_header(facts.original)
        return {
            'format': 'MODEL-lock/1',
            'entry': name,
            'modules': {
                name: dict(
                    version=header.removesuffix('.0') if header else SOURCE_VERSION,
                    sha256=hashlib.sha256(facts.original.encode()).hexdigest(),
                    imports={},
                ),
            },
        }
    modules = {
        module.namespace: {
            'version': module.version,
            'sha256': hashlib.sha256(module.source.encode()).hexdigest(),
            'imports': aliases,
        }
        for module, aliases in _walk(entry)
    }
    records = {
        module.namespace: module.package_record
        for module, _ in _walk(entry)
        if hasattr(module, 'package_record')
    }
    if any(record.get('kind') == 'dictionary' for record in records.values()):
        for namespace, record in records.items():
            modules[namespace]['package'] = record
    return dict(format='MODEL-lock/1', entry=entry.namespace, modules=modules)


def sources(
    facts: dict[Atom, str],
) -> dict[str, dict[str, Any]]:
    """
    Collect source text for the linked modules.

    Parameters
    ----------
    facts : dict
        Ground assertions and associated schema metadata.

    Returns
    -------
    dict
        Source metadata for each reachable module.
    """
    if not isinstance(facts, Facts) or not hasattr(facts, 'module'):
        return {}
    return {
        module.namespace: {'source': module.source, 'imports': aliases}
        for module, aliases in _walk(facts.module)
    }


# !SECTION
