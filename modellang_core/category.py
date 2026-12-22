"""Exhaustive checks of finite categories in diagram order (f then g)."""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from .kernel import require
from .logic import ID

STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'category.model'


@dataclass
class Category:
    identities: dict
    arrows: dict
    table: dict
    triples: int

    def summary(self):
        counts = (
            (len(self.identities), 'object'),
            (len(self.arrows), 'morphism'),
            (len(self.table), 'composable pair'),
            (self.triples, 'composable triple'),
        )
        sizes = ', '.join(f'{n} {noun}' + ('' if n == 1 else 's') for n, noun in counts)
        return sizes + ' — identity and associativity checks passed'

    def compose(
        self,
        f,
        g,
    ):
        require((f, g) in self.table, f'cannot compose {f} then {g}')
        return self.table[f, g]


def check_table(
    identities,
    arrows,
    explicit,
):
    """Return a complete table, or identify the pair or triple that fails."""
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
    node,
    declare,
):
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
    module,
    block,
):
    alias = next((k for k, v in module.imports.items() if v.path == STANDARD), None)
    block.check(alias, 'categories requires a direct import of std.category')
    prefix = alias + '.'
    facts = module.program[1]
    categories = {}
    names = set()

    def declare(
        name,
        row,
    ):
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
            role,
            x,
            y,
            node=node,
            name=name,
        ):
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
    args,
    program,
):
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


def command(
    argv,
):
    from .certificates import checked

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
    try:
        args = parser.parse_args(argv)
        program = checked(args.file.read_text(encoding='utf8'), args.file)
        request = [args.op]
        if args.op == 'table':
            request.append(args.name)
        if args.op == 'compose':
            request.extend([args.first, 'then', args.second])
        print(evaluate(request, program))
    except SystemExit as exc:
        return exc.code
    except (ValueError, OSError, RecursionError) as exc:
        print(f'model category: {exc}', file=sys.stderr)
        return 2
    return 0
