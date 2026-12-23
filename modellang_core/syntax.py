"""
Native MODEL syntax. Both layouts compile to the same atoms and Horn clauses.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .logic import ID, Program, Rule, legacy, variables
from .logic import parse_atom as read_atom

REF = rf'{ID}(?:\.{ID})?'
TERM = rf'(?:\?{ID}|{REF}|0|[1-9][0-9]*)'


SOURCE_VERSION = '1'
CURRENT_HEADERS = (SOURCE_VERSION, '0.1.0')


def source_level(
    version: str | None,
) -> int:
    """Return the parser feature level for a supported source header."""
    if version in CURRENT_HEADERS:
        return 27
    if version and re.fullmatch(r'0[.](?:[2-9]|1[0-9]|2[0-7])(?:[.]0)?', version):
        return int(version.split('.')[1])
    return 0


def source_header(
    source: str,
) -> str | None:
    """Read the source header without shifting diagnostic locations."""
    match = re.search(r'(?m)^version *: *([^ #\n]+) *(?:#.*)?$', source)
    return match[1] if match else None


def document_level(
    source: str,
) -> int:
    """Select the parser while retaining implicit and period syntax."""
    header = source_header(source)
    if header == SOURCE_VERSION and re.search(
        r'(?m)^(?:declarations *: *implicit *(?:#.*)?$|ontology +\w+ *\.)',
        source,
    ):
        return 2
    return source_level(header)


def parse_atom(
    text,
):
    return read_atom(text, REF, TERM)


@dataclass
class Node:
    line: int
    text: str
    children: list = field(default_factory=list)

    def check(
        self,
        condition,
        message,
    ):
        if not condition:
            raise ValueError(f'line {self.line}: {message}')

    def leaf(self):
        self.check(not self.children, 'unexpected nested block')
        return self.text

    def mapping(self):
        seen = set()
        self.check(self.children, 'expected a nonempty block')
        for child in self.children:
            key, sep, value = child.text.partition(':')
            key, value = key.strip(), value.strip()
            child.check(
                sep and key and bool(value) != bool(child.children),
                'expected key: value or key: followed by a block',
            )
            child.check(key not in seen, f'duplicate key {key}')
            seen.add(key)
            yield key, value, child


def tree(
    source,
):
    root = Node(1, '')
    stack = [root]
    for line, raw in enumerate(source.splitlines(), 1):
        # A URI in angle brackets can contain a fragment identifier.
        raw = re.sub(
            r'<[A-Za-z][A-Za-z0-9+.\-]*:[^<>\s]*>|#.*',
            lambda m: '' if m[0].startswith('#') else m[0],
            raw,
        ).rstrip()
        if not raw:
            continue
        n = Node(line, raw.strip())
        spaces = len(raw) - len(raw.lstrip(' '))
        depth = spaces // 2
        n.check(
            '\t' not in raw and spaces % 2 == 0 and depth < len(stack),
            'use two spaces per level, without tabs or skipped levels',
        )
        n.check(depth <= 64, 'nesting exceeds 64 levels')
        stack = stack[: depth + 1]
        stack[-1].children.append(n)
        stack.append(n)
    return root


def fields(
    text,
):
    return [s.strip() for s in text.split(',')]


def atom(
    text,
):
    text = ' '.join(text.split())
    if text.startswith(('¬', 'not ')):
        from .logic import opposite

        body = text.removeprefix('¬').strip() if text.startswith('¬') else text[4:]
        if body.startswith(('¬', 'not ')):
            raise ValueError('expected one negation per literal')
        return opposite(atom(body))
    if m := re.fullmatch(rf'({TERM}) is_a ({REF})', text):
        return ('isa', *m.groups())
    if m := re.fullmatch(rf'({TERM}) has_a ({REF}) ({TERM})', text):
        return parse_atom(f'{m[1]} has {m[2]} {m[3]}')
    if m := re.fullmatch(rf'({TERM}) ({REF}|⊆|∈) ({TERM})', text):
        x, p, y = m.groups()
        if p not in {'isa', 'has_a', 'is_a', 'has', 'is'}:
            return ({'⊆': 'subset_of', '∈': 'member_of'}.get(p, p), x, y)
    return parse_atom(text)


def atoms(
    text,
    node,
):
    if text:
        return tuple(atom(s) for s in re.split(r'\s+and\s+|∧', text))
    result = []
    for child in node.children:
        child.check(child.leaf().startswith('- '), 'expected - followed by an atom')
        result.append(atom(child.text[2:]))
    node.check(result, 'missing atom')
    return tuple(result)


class Facts(dict):
    """
    Keep declarations alongside the ground facts without asserting existence.
    """

    def __init__(self):
        super().__init__()
        self.declared = set()


class Selection(tuple):
    def __new__(
        cls,
        cols,
        body,
        label,
    ):
        obj = super().__new__(cls, (cols, body))
        obj.label = label
        return obj


def compile_native(
    source,
    *,
    scripts=False,
    concepts=False,
):
    facts, rules, commands, labels, sections = Facts(), [], [], set(), set()
    facts.scripts = {}
    facts.slots, facts.fixed, facts.exclusions = {}, [], []
    name = None

    def fact(
        a,
    ):
        n.check(not variables([a]), 'expected a ground fact')
        facts.setdefault(a, f'fact line {n.line}')

    def clause(
        label,
        body,
        head,
        theorem=False,
    ):
        n.check(label not in labels, f'duplicate label {label}')
        labels.add(label)
        n.check(
            not (variables([head]) - variables(body)),
            'unbound conclusion variable',
        )
        r = Rule(label, body, head)
        if theorem:
            commands.append(('theorem', r))
        else:
            rules.append(r)

    def inheritance(
        child,
        parent,
    ):
        n.check(re.fullmatch(REF, child) and re.fullmatch(REF, parent), 'invalid class')
        label = f'is_a({child},{parent})'
        if label not in labels:
            clause(label, (('isa', '?x', child),), ('isa', '?x', parent))

    def prop(
        owner,
        key,
        value,
    ):
        if section == 'has_a':
            n.check(
                re.fullmatch(REF, owner) and '?' not in value,
                'expected class and fixed value',
            )
            label = f'has_a({owner},{key},{value})'
            if label not in labels:
                clause(
                    label,
                    (('isa', '?x', owner),),
                    parse_atom(f'?x has {key} {value}'),
                )
        else:
            fact(parse_atom(f'{owner} has {key} {value}'))

    def named(
        label,
        body,
        heads,
    ):
        n.check(re.fullmatch(ID, label), 'invalid label')
        n.check(
            section != 'theorems' or len(heads) == 1,
            'one theorem conclusion required',
        )
        for i, head in enumerate(heads):
            clause(
                label if not i else f'{label}({i + 1})',
                body,
                head,
                section == 'theorems',
            )

    def classes(
        node,
        parent=None,
    ):
        nonlocal n
        for n in node.children:
            key = n.text.removeprefix('- ').removesuffix(':')
            n.check(
                re.fullmatch(ID, key) and (not n.children or n.text.endswith(':')),
                'expected class name',
            )
            n.check(
                key not in facts.declared,
                f'duplicate class {key}, use is_a for multiple parents',
            )
            facts.declared.add(key)
            if parent:
                inheritance(key, parent)
            if concepts and any(
                c.text.partition(':')[0] in concept.KEYS
                or c.text.partition(':')[2].strip()
                for c in n.children
            ):
                concept.definition(key, n, facts, inheritance, clause)
            else:
                classes(n, key)

    if concepts:
        from . import concepts as concept
    n = tree(source)
    try:
        for header, value, block in n.mapping():
            n = block
            if concepts and header == 'prove':
                header = 'proofs'
            if concepts and header == 'instance_of':
                header = 'instances'
            match = re.fullmatch(rf'({ID})(?:\[([0-9]+)\])?\{{([^}}]+)\}}', header)
            section = match[1] if match else header
            n.check(section not in sections, f'duplicate section {section}')
            sections.add(section)
            if section == 'declarations':
                n.check(
                    not match
                    and value == 'implicit'
                    and not block.children
                    and source_header(source) == SOURCE_VERSION,
                    'invalid declarations header',
                )
                continue
            if section in ('ontology', 'version'):
                n.check(not match, 'invalid header')
                if section == 'ontology':
                    n.check(re.fullmatch(ID, value), 'invalid ontology name')
                    name = value
                else:
                    n.check(
                        value == SOURCE_VERSION or source_level(value) == 2,
                        'unsupported language version',
                    )
                continue
            n.check(not value, 'expected indented block')
            if match:
                cols = fields(match[3])
                schemas = {
                    'is_a': ['subclass', 'superclass'],
                    'instances': ['entity', 'class'],
                    'facts': ['entity', 'class'],
                    'rules': ['name', 'if', 'then'],
                    'theorems': ['name', 'if', 'then'],
                }
                if section in ('properties', 'has_a'):
                    n.check(
                        len(cols) > 1
                        and len(set(cols)) == len(cols)
                        and all(re.fullmatch(REF, c) for c in cols),
                        'invalid property columns',
                    )
                else:
                    n.check(
                        cols == schemas.get(section),
                        'unsupported table or column names',
                    )
                if match[2]:
                    n.check(int(match[2]) == len(block.children), 'incorrect row count')
                for n in block.children:
                    row = fields(n.leaf())
                    n.check(len(row) == len(cols) and all(row), 'invalid table row')
                    if section == 'is_a':
                        inheritance(*row)
                    elif section in ('instances', 'facts'):
                        fact(parse_atom(f'{row[0]} is a {row[1]}'))
                    elif section in ('rules', 'theorems'):
                        named(row[0], atoms(row[1], n), atoms(row[2], n))
                    elif cols in (
                        ['class', 'property', 'value'],
                        ['entity', 'property', 'value'],
                    ):
                        prop(*row)
                    else:
                        for key, val in zip(cols[1:], row[1:], strict=False):
                            prop(row[0], key, val)
            elif section == 'classes':
                classes(block)
            elif section in ('facts', 'proofs'):
                for n in block.children:
                    n.check(
                        n.leaf().startswith('- '),
                        'expected - followed by a ground atom',
                    )
                    a = atom(
                        n.text[2:].replace(' instance_of ', ' is_a ')
                        if concepts
                        else n.text[2:],
                    )
                    n.check(not variables([a]), 'ground atom required')
                    if section == 'facts':
                        fact(a)
                    else:
                        commands.append(('prove', a))
            elif section in ('instances', 'is_a'):
                for key, val, _n in block.mapping():
                    grouped = val.startswith('[') and val.endswith(']')
                    for item in fields(val[1:-1]) if grouped else [val]:
                        if section == 'is_a':
                            inheritance(key, item)
                        else:
                            x, cls = (item, key) if grouped else (key, item)
                            fact(parse_atom(f'{x} is a {cls}'))
            elif section in ('has_a', 'properties'):
                for owner, _, sub in block.mapping():
                    for key, val, _n in sub.mapping():
                        prop(owner, key, val)
            elif section in ('rules', 'theorems', 'queries'):
                for label, val, n in block.mapping():
                    n.check(re.fullmatch(ID, label), 'invalid label')
                    if val:
                        left, sep, right = val.partition('⇒')
                        n.check(
                            section != 'queries'
                            and sep
                            and left.strip()
                            and right.strip(),
                            'expected implication or indented fields',
                        )
                        named(label, atoms(left, n), atoms(right, n))
                        continue
                    data = {k: (v, c) for k, v, c in n.mapping()}
                    if section == 'queries':
                        n.check(
                            data.keys() == {'select', 'where'},
                            'expected select and where',
                        )
                        cols = tuple(fields(data['select'][0]))
                        body = atoms(*data['where'])
                        n.check(
                            len(set(cols)) == len(cols)
                            and set(cols) <= variables(body),
                            'expected distinct bound variables',
                        )
                        commands.append(('select', Selection(cols, body, label)))
                    else:
                        if scripts and section == 'theorems' and 'proof' in data:
                            proof = data.pop('proof')[1]
                            steps = [c.leaf() for c in proof.children]
                            proof.check(
                                steps
                                and steps[-1] == '- qed'
                                and all(
                                    re.fullmatch(r'- apply: [A-Za-z_][A-Za-z_0-9.]*', v)
                                    for v in steps[:-1]
                                ),
                                'expected apply steps followed by qed',
                            )
                            facts.scripts[label] = [v[9:] for v in steps[:-1]]
                        pair = ('given', 'infer' if section == 'rules' else 'prove')
                        if 'if' in data:
                            pair = ('if', 'then')
                        n.check(
                            data.keys() == set(pair),
                            f'expected {pair[0]} and {pair[1]}',
                        )
                        named(label, *(atoms(*data[k]) for k in pair))
            else:
                raise ValueError(f'unknown section {section}')
    except ValueError as exc:
        if str(exc).startswith('line '):
            raise
        raise ValueError(f'line {n.line}: {exc}') from None
    if name is None:
        raise ValueError('missing ontology: NAME')
    return name, facts, rules, commands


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
        Name, ground facts, rules and pending commands.

    Raises
    ------
    ValueError
        If syntax or linking fails.
    OSError
        If an imported file cannot be read.
    """
    if document_level(source) >= 3:
        from .modules import link

        return link(source, path)
    first = next(
        (
            s.strip()
            for raw in source.splitlines()
            if (s := raw.partition('#')[0].strip())
        ),
        '',
    )
    return (
        legacy(source)
        if re.match(r'ontology\s+\w+\s*\.', first)
        else compile_native(source)
    )


def dump_ir(
    program: Program,
) -> str:
    """
    Serialize the logical representation without source positions.

    Parameters
    ----------
    program : Program
        Parsed ontology.

    Returns
    -------
    str
        Indented JSON with stable key ordering.
    """
    name, facts, rules, commands = program

    def encode(
        obj,
    ):
        return vars(obj) if isinstance(obj, Rule) else obj

    return json.dumps(
        dict(
            ontology=name,
            **getattr(facts, 'schema', {}),
            classes=sorted(getattr(facts, 'declared', ())),
            facts=sorted(facts),
            rules=sorted(rules, key=lambda r: r.name),
            commands=[(k, getattr(a, 'label', None), a) for k, a in commands],
        ),
        default=encode,
        indent=2,
        sort_keys=True,
    )


def compact(
    a,
):
    if a[0].startswith('¬'):
        from .logic import opposite

        return '¬' + compact(opposite(a))
    p, x, y = a
    return f'{x} is_a {y}' if p == 'isa' else f'{x} has_a {p} {y}'


def serialize(
    program: Program,
    table: bool = False,
    *,
    structured: bool = False,
    implicit: bool = True,
) -> str:
    """
    Write native syntax, preserving order within command groups.

    Parameters
    ----------
    program : Program
        Parsed ontology.
    table : bool, optional
        Use tabular layout where supported.
    structured : bool, optional
        Expand supported statements into structured blocks.
    implicit : bool, optional
        Emit the headers for a standalone implicit ontology.

    Returns
    -------
    str
        Native MODEL source.
    """
    name, facts, rules, commands = program
    if hasattr(facts, 'module'):
        return facts.module.format(table)
    out = [f'ontology: {name}']
    if implicit:
        out.extend(['version: 1', 'declarations: implicit'])

    def section(
        title,
        rows,
    ):
        if rows:
            out.extend(['', title + ':', *('  ' + row for row in rows)])

    def mapping(
        title,
        columns,
        pairs,
    ):
        if table:
            section(title + '{' + columns + '}', [f'{x},{y}' for x, y in pairs])
        else:
            groups = {}
            for x, y in pairs:
                groups.setdefault(x, []).append(y)
            section(
                title,
                [
                    f'{x}: ' + (ys[0] if len(ys) == 1 else '[' + ', '.join(ys) + ']')
                    for x, ys in groups.items()
                ],
            )

    section('classes', ['- ' + c for c in sorted(getattr(facts, 'declared', ()))])
    edges, props, explicit = [], [], []
    for r in rules:
        pred, var, cls = r.body[0]
        p, x, y = r.head
        if (
            len(r.body) == 1
            and pred == 'isa'
            and not p.startswith('¬')
            and var.startswith('?')
            and x == var
            and not y.startswith('?')
            and (
                r.name.startswith(('is_a(', 'has_a('))
                or re.fullmatch('english_[0-9]+', r.name)
            )
        ):
            if p == 'isa':
                edges.append((cls, y))
            else:
                props.append((cls, p, y))
        else:
            explicit.append(r)
    mapping('is_a', 'subclass,superclass', list(dict.fromkeys(edges)))
    groups = {}
    extra = []
    for cls, key, val in dict.fromkeys(props):
        sub = groups.setdefault(cls, {})
        if key in sub:
            extra.append((cls, key, val))
        else:
            sub[key] = val
    if table:
        section(
            'has_a{class,property,value}',
            [','.join(row) for row in dict.fromkeys(props)],
        )
        groups, extra = {}, []
    section(
        'has_a',
        [
            line
            for cls, sub in groups.items()
            for line in [cls + ':', *(f'  {k}: {v}' for k, v in sub.items())]
        ],
    )
    labels = {r.name for r in rules} | {a.name for k, a in commands if k == 'theorem'}

    def unique(
        i,
    ):
        label = f'generated_{i}'
        while label in labels:
            label += '_'
        labels.add(label)
        return label

    for i, (cls, key, val) in enumerate(extra):
        explicit.append(Rule(unique(i), (('isa', '?x', cls),), (key, '?x', val)))
    memberships = [(x, y) for p, x, y in facts if p == 'isa']
    if table or len({x for x, _ in memberships}) == len(memberships):
        mapping('instances', 'entity,class', memberships)
    else:
        grouped = {}
        for x, y in memberships:
            grouped.setdefault(y, []).append(x)
        section('instances', [f'{c}: [{', '.join(xs)}]' for c, xs in grouped.items()])
    section('facts', ['- ' + compact(a) for a in facts if a[0] != 'isa'])
    for kind, items in [
        ('rules', explicit),
        ('theorems', [a for k, a in commands if k == 'theorem']),
    ]:
        rows = []
        plans = getattr(facts, 'scripts', {}) if kind == 'theorems' else {}
        tabular = table and not plans
        for i, r in enumerate(items):
            label = r.name if re.fullmatch(ID, r.name) else unique(i)
            body = ' ∧ '.join(map(compact, r.body))
            head = compact(r.head)
            if tabular:
                rows.append(f'{label},{body},{head}')
            elif (structured or plans) and kind == 'theorems':
                rows.extend([label + ':', '  given: ' + body, '  prove: ' + head])
                if label in plans:
                    rows.extend(
                        [
                            '  proof:',
                            *['    - apply: ' + step for step in plans[label]],
                            '    - qed',
                        ],
                    )
            else:
                rows.append(f'{label}: {body} ⇒ {head}')
        section(kind + ('{name,if,then}' if tabular else ''), rows)
    section('proofs', ['- ' + compact(a) for k, a in commands if k == 'prove'])
    rows = []
    for i, query in enumerate(a for k, a in commands if k == 'select'):
        cols, body = query
        label = getattr(query, 'label', f'query_{i + 1}')
        rows.extend([f'{label}:', '  select: ' + ', '.join(cols), '  where:'])
        rows.extend('    - ' + compact(a) for a in body)
    section('queries', rows)
    result = '\n'.join(out)
    compile_native(result, scripts=True)
    return result
