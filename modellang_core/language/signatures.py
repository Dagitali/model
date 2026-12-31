"""
:mod:`modellang_core.language.signatures` module.

Register local declarations and resolve predicate types and cardinalities.
"""

from __future__ import annotations

import re

from ..logic.formulas import OPERATORS
from .records import SCALARS, Module, Signature, typed_facts
from .source import Node

# SECTION: FUNCTIONS


def read_schema(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register the types and predicates in the schema blocks.

    Parameters
    ----------
    module : Module
        Module with its imports already linked.
    blocks : dict
        Source sections indexed by header.
    """
    _, facts, _, _ = module.program
    schema = typed_facts(facts, 'expected declared classes', 'declared')
    module.declaration_lines = schema.class_lines.copy()

    def register(
        key: str,
        kind: str,
        node: Node,
    ) -> None:
        """
        Reject repeated declarations while allowing repeated fact uses.

        Parameters
        ----------
        key, kind : str
            Local name and declaration category.
        node : Node
            Explicit declaration in this module.
        """
        with node.locate_errors():
            if key in module.declaration_lines:
                previous = module.symbols[key]
                reason = ''
                if {previous, kind} <= {'formula predicate', 'predicate'}:
                    reason = ': incompatible signatures'
                elif previous != kind:
                    article = 'an' if previous == 'individual' else 'a'
                    reason = (
                        f': already denotes {article} {previous}, cannot declare {kind}'
                    )
                node.fail(
                    f'duplicate declaration {key}{reason}'
                    f' (first declared on line {module.declaration_lines[key]})',
                )
            module.declare(key, kind)
            module.declaration_lines[key] = node.line

    for key in sorted(schema.declared):
        module.declare(key, 'class')
    if 'propositions' in blocks:
        for node in blocks['propositions'].children:
            node.check(node.leaf().startswith('- '), 'use - Name for propositions')
            name = node.text[2:]
            node.check(name not in module.symbols, f'duplicate declaration {name}')
            node.check(name not in OPERATORS, f'reserved proposition name {name}')
            try:
                module.declare(name, 'proposition')
            except ValueError as error:
                node.fail(str(error))
    if 'individuals' in blocks:
        for node in blocks['individuals'].children:
            node.check(node.leaf().startswith('- '), 'use - Name for individuals')
            register(node.text[2:], 'individual', node)
    for p, x, _ in facts:
        if p.removeprefix('¬') == 'isa' and '.' not in x:
            module.declare(x, 'individual')
    if 'predicates' in blocks:
        for key, value, node in blocks['predicates'].mapping():
            with node.locate_errors():
                node.check(
                    key not in OPERATORS and key != 'instance_of',
                    f'reserved predicate name {key}',
                )
                register(key, 'formula predicate', node)
                node.leaf()
                types = [part.strip() for part in value[1:-1].split(',')]
                node.check(
                    value.startswith('[') and value.endswith(']') and all(types),
                    f'{key} requires a nonempty list of argument types',
                )
                module.predicate_types[f'{module.namespace}.{key}'] = tuple(
                    t if t in SCALARS else module.resolve(t, 'class') for t in types
                )
    for section in ('attributes', 'relations'):
        if section not in blocks:
            continue
        for key, _, node in blocks[section].mapping():
            node.check(
                module.minor < 17 or key != 'instance_of',
                'reserved membership predicate',
            )
            register(key, 'predicate', node)
            fields = {k: (v, child) for k, v, child in node.mapping() if child.leaf()}
            node.check(
                {'domain', 'range'}
                <= fields.keys()
                <= {'domain', 'range', 'cardinality'},
                f'{key} requires domain, range and optional cardinality',
            )
            domain, location = fields['domain']
            with location.locate_errors():
                domain = module.resolve(domain, 'class')
            target, location = fields['range']
            if section == 'attributes':
                location.check(target in SCALARS, f'unknown scalar type {target}')
            else:
                with location.locate_errors():
                    target = module.resolve(target, 'class')
            bounds, _ = fields.get('cardinality', ('0..*', node))
            m = re.fullmatch(r'([0-9]+)(?:\.\.([0-9]+|\*))?', bounds)
            if not m:
                node.fail(f'invalid cardinality {bounds}')
            lo = int(m[1])
            hi = None if m[2] == '*' else int(m[2] or m[1])
            node.check(hi is None or hi >= lo, f'reversed cardinality {bounds}')
            module.signatures[f'{module.namespace}.{key}'] = Signature(
                section[:-1],
                domain,
                target,
                lo,
                hi,
            )


# !SECTION
