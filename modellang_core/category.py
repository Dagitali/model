"""
:mod:`modellang_core.category` module.

Check finite categories by exhaustive enumeration.

Notes
-----
Composition follows diagram order. The first arrow is applied before the
second.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Self

from .commands import run_report
from .kernel import require
from .logic import ID, Program
from .syntax import Node

if TYPE_CHECKING:
    from .modules import Module

# SECTION: CONSTANTS


STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'category.model'


# !SECTION


# SECTION: DATA CLASSES


@dataclass
class Category:
    """
    Represent a finite category with a checked composition table.

    Attributes
    ----------
    identities : dict
        Identity arrow for each object.
    arrows : dict
        Source and target objects of each arrow.
    table : dict
        Composite arrow for each composable pair.
    triples : int
        Number of composable triples checked for associativity.
    """

    identities: dict
    arrows: dict
    table: dict
    triples: int

    def summary(self: Self) -> str:
        """
        Summarize the size and verified laws of the category.

        Returns
        -------
        str
            Object and arrow counts with the verification outcome.
        """
        counts = (
            (len(self.identities), 'object'),
            (len(self.arrows), 'morphism'),
            (len(self.table), 'composable pair'),
            (self.triples, 'composable triple'),
        )
        sizes = ', '.join(f'{n} {noun}' + ('' if n == 1 else 's') for n, noun in counts)
        return sizes + ' — identity and associativity checks passed'

    def compose(
        self: Self,
        f: str,
        g: str,
    ) -> str:
        """
        Look up the arrow obtained by following the first with the second.

        Parameters
        ----------
        f : str
            First arrow in diagram order.
        g : str
            Second arrow in diagram order.

        Returns
        -------
        str
            Name of the composite arrow.
        """
        require((f, g) in self.table, f'cannot compose {f} then {g}')
        return self.table[f, g]


# !SECTION


# SECTION: FUNCTIONS


def check_table(
    identities: dict[str, str],
    arrows: dict[str, tuple[str, str]],
    explicit: dict[tuple[str, str], str],
) -> Category:
    """
    Complete the composition table and check the category laws.

    Parameters
    ----------
    identities : dict
        Identity arrows indexed by object.
    arrows : dict
        Arrow endpoints indexed by name.
    explicit : dict
        Declared composites by arrow pair.

    Returns
    -------
    Category
        Validated category and its complete table.

    Raises
    ------
    ValueError
        If an identity, composite or associativity check fails.
    """
    table = dict(explicit)
    outgoing = {x: [] for x in identities}
    for f, (x, _y) in arrows.items():
        outgoing[x].append(f)
    for (f, g), result in explicit.items():
        for name in (f, g, result):
            require(name in arrows, 'unknown morphism ' + name)
        x, y = arrows[f]
        z, w = arrows[g]
        require(y == z, f'cannot compose {f} then {g}. {y} differs from {z}')
        require(
            arrows[result] == (x, w),
            f'{f} then {g} must have type {x} -> {w}, got {result}',
        )
    for f, (x, y) in arrows.items():
        for pair, law in (((identities[x], f), 'right'), ((f, identities[y]), 'left')):
            result = table.setdefault(pair, f)
            require(
                result == f,
                f'{law} identity fails for {pair[0]} then {pair[1]}. Expected {f}, got {result}',
            )
    for f, (_, y) in arrows.items():
        for g in outgoing[y]:
            require((f, g) in table, f'missing composition {f} then {g}')
    triples = 0
    for (f, g), fg in table.items():
        for h in outgoing[arrows[g][1]]:
            left = table[fg, h]
            right = table[f, table[g, h]]
            if left != right:
                raise ValueError(
                    f'associativity fails. ({f} then {g}) then {h} = {left}, but {f} then ({g} then {h}) = {right}',
                )
            triples += 1
    return Category(identities, arrows, table, triples)


def parse_category(
    node: Node,
    declare: Callable[[str, Node], None],
) -> Category:
    """
    Parse objects, arrows and explicit composites.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.
    declare : callable
        Callback that registers a symbol.

    Returns
    -------
    Category
        Category with declared objects and arrows.
    """
    sections = {key: (val, part) for key, val, part in node.mapping()}
    node.check(
        'objects' in sections
        and sections.keys() <= {'objects', 'morphisms', 'composition'},
        'expected objects and optional morphisms and composition',
    )
    identities = {}
    arrows = {}
    table = {}
    val, objects = sections['objects']
    if val:
        objects.check(val == '[]', 'expected object to identity mapping or []')
    else:
        for obj, identity, row in objects.mapping():
            declare(obj, row)
            declare(identity, row)
            identities[obj] = identity
            arrows[identity] = (obj, obj)
    if 'morphisms' in sections:
        for name, value, row in sections['morphisms'][1].mapping():
            declare(name, row)
            m = re.fullmatch(rf'({ID})\s*(?:->|→)\s*({ID})', value)
            row.check(m, 'expected SOURCE -> TARGET')
            row.check(
                all(x in identities for x in m.groups()),
                'undeclared endpoint for ' + name,
            )
            arrows[name] = m.groups()
    if 'composition' in sections:
        for pair, result, row in sections['composition'][1].mapping():
            m = re.fullmatch(rf'({ID}) then ({ID})', pair)
            row.check(m and result, 'expected FIRST then SECOND: RESULT')
            table[m.groups()] = result
    try:
        return check_table(identities, arrows, table)
    except ValueError as exc:
        node.check(False, str(exc))


def read_block(
    module: Module,
    block: Node,
) -> dict[str, Category]:
    """
    Register finite categories and their derived relationships.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Root of the indented declarations to read.

    Returns
    -------
    dict
        Checked categories indexed by name.
    """
    alias = next((k for k, v in module.imports.items() if v.path == STANDARD), None)
    block.check(alias, 'categories requires a direct import of std.category')
    prefix = alias + '.'
    facts = module.program[1]
    categories = {}
    names = set()

    def declare(
        name: str,
        row: Node,
    ) -> None:
        """
        Register an object or arrow at its source location.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        row : object
            Current record in the input sequence.
        """
        row.check(
            re.fullmatch(ID, name) and name not in names,
            'invalid or duplicate category identifier ' + name,
        )
        names.add(name)

    for name, _, node in block.mapping():
        declare(name, node)
        category = parse_category(node, declare)
        categories[name] = category

        def add(
            role: str,
            x: str,
            y: str,
            node: Node = node,
            name: str = name,
        ) -> None:
            """
            Record a category relationship with its supporting declaration.

            Parameters
            ----------
            role : str
                Predicate identifying the category relationship.
            x : str
                Subject of the generated fact.
            y : str
                Object of the generated fact.
            node : Node, optional
                Parsed declaration with its source location.
            name : str, optional
                Identifier to look up or declare.
            """
            facts[
                'isa' if role == 'isa' else prefix + role,
                x,
                prefix + y if role in ('isa', 'satisfies') else y,
            ] = f'categories line {node.line} · {name}'

        add('isa', name, 'FiniteCategory')
        for law in (
            'TotalComposition',
            'LeftIdentity',
            'RightIdentity',
            'Associativity',
        ):
            add('satisfies', name, law)
        for obj, identity in category.identities.items():
            add('isa', obj, 'Object')
            add('object_of', obj, name)
            add('identity', obj, identity)
            add('isa', identity, 'Identity')
        for f, (x, y) in category.arrows.items():
            add('isa', f, 'Morphism')
            add('morphism_of', f, name)
            add('source', f, x)
            add('target', f, y)
        for (f, g), result in category.table.items():
            pair = f'{f}_then_{g}'
            declare(pair, node)
            add('isa', pair, 'Composition')
            add('first', pair, f)
            add('second', pair, g)
            add('result', pair, result)
            x, y = category.arrows[f]
            if (
                result == category.identities[x]
                and category.table.get((g, f)) == category.identities[y]
            ):
                add('inverse_of', f, g)
    return categories


def evaluate(
    args: list[str],
    program: Program,
) -> str:
    """
    Inspect a category or evaluate a composite arrow.

    Parameters
    ----------
    args : sequence
        Operands in the order supplied by the caller.
    program : Program
        Parsed ontology, facts, rules and commands.

    Returns
    -------
    str
        Report or composition result.

    Raises
    ------
    ValueError
        If the requested morphism or operation is unknown.
    """
    cats = getattr(program[1], 'categories', {})
    require(cats, 'load an ontology with a categories block')
    if args == ['report']:
        return '\n'.join(k + ' — ' + c.summary() for k, c in cats.items())
    if len(args) == 2 and args[0] == 'table':
        require(args[1] in cats, 'unknown category ' + args[1])
        return (
            '\n'.join(
                f'{f} then {g} = {h}' for (f, g), h in cats[args[1]].table.items()
            )
            or 'No composable pairs.'
        )
    if len(args) == 4 and args[0] == 'compose' and args[2] == 'then':
        _, f, _, g = args
        for cat in cats.values():
            if f in cat.arrows:
                return f'{f} then {g} = {cat.compose(f, g)}'
        raise ValueError('unknown morphism ' + f)
    raise ValueError('expected report, table NAME or compose FIRST then SECOND')


def _render_command(
    args: argparse.Namespace,
) -> str:
    """
    Inspect a category or compose morphisms in the specified order.

    Parameters
    ----------
    args : argparse.Namespace
        Ontology path and selected category or morphisms.

    Returns
    -------
    str
        Formatted category result.
    """
    from .validation import checked_file

    program = checked_file(args.file)
    request = [args.op]
    if args.op == 'table':
        request.append(args.name)
    if args.op == 'compose':
        request.extend([args.first, 'then', args.second])
    return evaluate(request, program)


def command(
    argv: list[str],
) -> int:
    """
    Run the category command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    parser = argparse.ArgumentParser(
        prog='model category',
        description='Check finite categories and inspect composition.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in (
        ('report', 'show exhaustive law checks'),
        ('table', 'list all defined composites'),
        ('compose', 'apply the first morphism then the second'),
    ):
        p = sub.add_parser(op, help=desc, description=desc)
        p.add_argument('file', type=Path)
        if op == 'table':
            p.add_argument('name')
        if op == 'compose':
            p.add_argument('first')
            p.add_argument('link', choices=['then'], metavar='then')
            p.add_argument('second')
    return run_report(parser, argv, _render_command)


# !SECTION
