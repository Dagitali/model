"""
:mod:`modellang_core.math.expressions.validation` module.

Bind mathematical declarations and validate finite graphs and rules.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from ...kernel import require
from ...language.source import Node
from ...lexical import ID, VARIABLE
from ...numeric_syntax import is_fuzzy, is_probabilistic
from .. import integers
from .evaluation import binary, evaluate
from .parser import BUILTINS, NEW, OPS, SECTIONS, TYPES, Expression, natural_term
from .structures import NaturalFunction, Table, as_set, finite, show, table

if TYPE_CHECKING:
    from ...language.resolution import Module

# SECTION: FUNCTIONS


def setup(
    module: Module,
    blocks: dict[str, Node],
) -> None:
    """
    Register named mathematical declarations and check their definitions.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    blocks : dict
        Source sections indexed by header.

    Raises
    ------
    ValueError
        If a mathematical declaration fails validation.
    """
    module.values = {}
    module.display = []
    module.math_ir = {}
    for dep in module.imports.values():
        module.values.update(getattr(dep, 'values', {}))
    module.nat_functions = {
        k for k, v in module.values.items() if isinstance(v, NaturalFunction)
    }
    if 'natural_functions' in blocks:
        for key, text, node in blocks['natural_functions'].mapping():
            match = re.fullmatch(rf'({ID})\(({VARIABLE})\)', key)
            if not match or not text:
                node.fail('expected function(?n): expression')
            name, var = match.groups()
            node.check(
                name not in module.symbols
                and name not in BUILTINS | NEW | integers.NAMES
                and name not in TYPES
                and name not in OPS
                and name
                not in {'expand', 'simplify', 'solve', 'factor', 'true', 'false'},
                'duplicate or reserved function name',
            )
            body = Expression(text, module, [var]).parse()
            node.check(
                natural_term(body, set(), {var}),
                'expected polynomial in a natural variable',
            )
            full = module.namespace + '.' + name
            module.declare(name, 'math')
            module.nat_functions.add(full)
            module.values[full] = NaturalFunction(var, body)
            module.math_ir[full] = dict(
                section='natural_functions',
                parameter=var,
                body=body,
            )
    for section, block in blocks.items():
        if section not in SECTIONS:
            continue
        for key, text, node in block.mapping():
            if module.minor >= 21 and section == 'evaluate':
                if 'fuzzy' in blocks and is_fuzzy(text):
                    node.check(
                        not is_probabilistic(text),
                        'membership and probability require separate expressions',
                    )
                    continue

                if is_probabilistic(text):
                    node.check(re.fullmatch(ID, key), 'invalid probability label')
                    continue
            node.check(
                re.fullmatch(ID, key)
                and key not in BUILTINS
                and (module.minor < 10 or key not in NEW)
                and key not in TYPES
                and key not in OPS,
                'invalid or reserved mathematical name',
            )
            full = module.namespace + '.' + key

            def read(
                s: str,
                variables: Sequence[str] = (),
            ) -> tuple[Any, ...]:
                """
                Parse an expression with the specified free variables.

                Parameters
                ----------
                s : str
                    Source text to interpret.
                variables : sequence, optional
                    Variables visible while parsing the expression.

                Returns
                -------
                tuple
                    Resolved tree for the supplied text.
                """
                return Expression(s, module, variables).parse()

            try:
                if section in ('functions', 'binary_relations'):
                    config = {k: v for k, v, _ in node.mapping()}
                    function = section == 'functions'
                    if not function and 'on' in config:
                        require(
                            'domain' not in config and 'codomain' not in config,
                            'choose on or domain and codomain',
                        )
                        config['domain'] = config['codomain'] = config.pop('on')
                    require(
                        set(config)
                        in (
                            {'domain', 'codomain', 'graph'},
                            {'domain', 'codomain', 'rule'},
                        ),
                        'expected domain, codomain and graph or rule',
                    )
                    dom = as_set(evaluate(read(config['domain']), module.values))
                    cod = as_set(evaluate(read(config['codomain']), module.values))
                    if 'rule' in config and not function:
                        match = re.fullmatch(
                            rf'\(({VARIABLE}),\s*({VARIABLE})\)\s*(?:->|↦)\s*(.+)',
                            config['rule'],
                        )
                        if not match or match[1] == match[2]:
                            raise ValueError('expected (?x, ?y) ↦ condition')
                        left, right, source = match.groups()
                        expression = read(source, [left, right])
                        pairs = []
                        for x, y in binary('×', dom, cod):
                            truth = evaluate(
                                expression,
                                module.values,
                                {left: x, right: y},
                            )
                            require(
                                isinstance(truth, bool),
                                'relation rule must be Boolean',
                            )
                            if truth:
                                pairs.append((x, y))
                        graph = frozenset(pairs)
                    elif 'rule' in config:
                        match = re.fullmatch(
                            rf'({VARIABLE})\s*(?:->|↦)\s*(.+)',
                            config['rule'],
                        )
                        if not match:
                            raise ValueError('expected ?x ↦ expression')
                        parameter, source = match.groups()
                        expression = read(source, [parameter])
                        pairs = []
                        for x in dom:
                            y = evaluate(expression, module.values, {parameter: x})
                            require(finite(y), 'expected finite function value')
                            pairs.append((x, y))
                        graph = frozenset(pairs)
                    else:
                        graph = evaluate(read(config['graph']), module.values)
                    value = table(dom, cod, graph, function)
                else:
                    node.check(text, 'expected expression')
                    value = evaluate(read(text), module.values)
                    if section == 'evaluate':
                        module.display.append((key, show(value)))
                        continue
                    require(
                        isinstance(
                            value,
                            {'numbers': Fraction, 'sets': frozenset, 'tuples': tuple}[
                                section
                            ],
                        ),
                        f'incorrect value for {section}',
                    )
                require(key not in module.symbols, 'duplicate mathematical name')
                module.declare(key, 'math')
                module.values[full] = value
                item = {'section': section, 'value': show(value)}
                if isinstance(value, Table):
                    item.update(
                        domain=show(value.domain),
                        codomain=show(value.codomain),
                    )
                module.math_ir[full] = item
            except ValueError as e:
                raise ValueError(f'line {node.line} ({key}): {e}') from None


# !SECTION
