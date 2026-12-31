"""
:mod:`modellang_core.language.declarations` module.

Bind local declarations in dependency order.
"""

from __future__ import annotations

import re

from ..lexical import ID
from ..logic.formulas import collect
from ..math import symbolic
from ..ontology.labels import read_labels
from . import domains
from .records import SCALARS as SCALARS
from .records import Module
from .records import Signature as Signature
from .records import _ModuleState as _ModuleState
from .signatures import read_schema
from .source import Node

# SECTION: PROTECTED FUNCTIONS


def _bind_constraints(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Collect symbolic declarations and validate their constraints.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a constraint is unsupported or ill-typed.
    """
    types: dict[str, str] = {}
    labels = {r[1] for r in module.formulas} | {
        module.namespace + '.' + r.name for r in module.program[2]
    }
    for section, kind in (('constraints', 'axiom'), ('goals', 'theorem')):
        if section not in blocks:
            continue
        for key, expr, node in blocks[section].mapping():
            label = module.namespace + '.' + key
            node.check(
                re.fullmatch(ID, key) and label not in labels,
                'invalid or duplicate formula name',
            )
            labels.add(label)
            for op, (pattern, sorts) in symbolic.PATTERNS.items():
                if m := re.fullmatch(pattern, expr):
                    terms = []
                    for t, sort in zip(m.groups(), sorts, strict=True):
                        if re.fullmatch(ID, t):
                            node.check(
                                t not in module.symbols
                                and types.setdefault(t, sort) == sort,
                                f'conflicting type for {t}',
                            )
                            t = module.namespace + '.' + t
                        terms.append(t)
                    module.formulas.append((kind, label, ('symbolic', op, *terms)))
                    break
            else:
                raise ValueError(f'line {node.line}: unsupported constraint {expr}')


# !SECTION


# SECTION: FUNCTIONS


def bind(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Bind declarations after the module's dependencies have been loaded.

    Parameters
    ----------
    module : Module
        Parsed module with resolved direct imports.
    blocks : dict
        Original section nodes used for declaration diagnostics.

    Notes
    -----
    Domain sections can introduce symbols before schema checks. Resolve
    vocabulary labels last so they see the completed symbol table.
    """
    domains.register(module, blocks)
    read_schema(module, blocks)
    if module.minor >= 17:
        from ..ontology import concepts

        concepts.signatures(module)
    domains.install(module, blocks)
    if module.minor >= 4:
        collect(module, blocks)
        if module.minor >= 17:
            concepts.exclusions(module)
        if module.minor >= 18:
            _bind_constraints(module, blocks)
    if module.minor >= 6:
        from ..logic.proofs import strategies

        strategies.collect(module, blocks)
    if module.minor >= 8:
        module.labels = read_labels(module, blocks.get('vocabulary'))


# !SECTION
