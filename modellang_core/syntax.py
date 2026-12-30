"""
:mod:`modellang_core.syntax` module.

Parse and serialize native MODEL source.

Notes
-----
Block and table layouts compile to the same atoms and Horn clauses.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from fractions import Fraction
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from .lexical import ID
from .lexical import REF as REF
from .logic import horn
from .logic.horn import Atom, Command, Program, Rule, legacy, variables
from .source_syntax import CURRENT_HEADERS as CURRENT_HEADERS
from .source_syntax import SOURCE_VERSION as SOURCE_VERSION
from .source_syntax import Node as Node
from .source_syntax import atom as atom
from .source_syntax import atoms as atoms
from .source_syntax import document_level as document_level
from .source_syntax import fields as fields
from .source_syntax import normalize_newlines
from .source_syntax import parse_atom as parse_atom
from .source_syntax import source_header as source_header
from .source_syntax import source_level as source_level
from .source_syntax import tree as tree

if TYPE_CHECKING:
    from .declarations import Module, Signature
    from .math.category import Category
    from .science.meteorology import Reading
    from .science.physics import Quantity
    from .tech.computer_science import Run

read_atom = horn.parse_atom

# SECTION: CLASSES


class DomainResults:
    """Describe optional domain outputs shared by modules and linked facts."""

    categories: dict[str, Category]
    search_runs: dict[str, Run]
    astronomy: dict[str, str]
    weather: dict[str, Reading]
    geology_results: dict[str, str]
    geology_ages: dict[str, tuple[Fraction, Fraction]]
    chemistry_results: dict[str, str]
    physics_symbols: dict[str, Quantity] | None
    physics_results: dict[str, str]


class Facts(dict[Atom, str], DomainResults):
    """
    Keep declarations alongside the ground facts without asserting existence.
    """

    original: str
    module: Module
    schema: dict[str, Any]
    signatures: dict[str, Signature]
    scripts: dict[str, list[str]]
    slots: dict[str, tuple[str, str]]
    fixed: list[tuple[str, str, str]]
    exclusions: list[tuple[str, str, int]]
    has_biology: bool
    math_values: dict[str, Any]
    temporal_results: list[tuple[str, str, list[str]]]
    modal_results: list[dict[str, Any]]

    def __init__(self: Self) -> None:
        """Initialize the fact mapping and its source metadata."""
        super().__init__()
        self.declared: set[str] = set()
        self.class_lines: dict[str, int] = {}
        self.premise_lines: dict[str, int] = {}
        self.premise_locations: dict[str, str] = {}


class Selection(tuple[tuple[str, ...], tuple[Atom, ...]]):
    """Pair a projected query with its optional source label."""

    label: str

    def __new__(
        cls: type[Self],
        cols: tuple[str, ...],
        body: tuple[Atom, ...],
        label: str,
    ) -> Self:
        """
        Attach a query label to the projected columns and body.

        Parameters
        ----------
        cols : sequence
            Variables in projection order.
        body : object
            Premises or expression forming the body.
        label : str
            Name used to identify the statement in reports.

        Returns
        -------
        Selection
            Tuple of columns and body with its attached label.
        """
        obj = super().__new__(cls, (cols, body))
        obj.label = label
        return obj


# !SECTION


# SECTION: FUNCTIONS


def append_section(
    out: list[str],
    title: str,
    rows: list[str],
) -> None:
    """
    Append a section and its indented rows.

    Parameters
    ----------
    out : list of str
        Source lines accumulated so far.
    title : str
        Heading to display.
    rows : sequence
        Records in the order in which they are processed.
    """
    if rows:
        out.extend(['', title + ':', *('  ' + row for row in rows)])


def compact(
    a: Atom,
) -> str:
    """
    Render an atom in compact MODEL syntax.

    Parameters
    ----------
    a : tuple
        Predicate, subject, and object of the assertion.

    Returns
    -------
    str
        Inline spelling of the signed atom.
    """
    if a[0].startswith('¬'):
        from .logic.horn import opposite

        return '¬' + compact(opposite(a))
    p, x, y = a
    return f'{x} is_a {y}' if p == 'isa' else f'{x} has_a {p} {y}'


def compile_native(
    source: str,
    *,
    scripts: bool = False,
    concepts: bool = False,
) -> Program:
    """
    Compile native declarations, facts, rules, and pending commands.

    Parameters
    ----------
    source : str
        Source text to interpret.
    scripts : bool, optional
        Whether to process proof scripts.
    concepts : bool, optional
        Whether to process concept declarations.

    Returns
    -------
    Program
        Ontology name, ground facts, rules, and commands.

    Raises
    ------
    ValueError
        If a header, section, or statement is malformed.
    """
    n = tree(source)
    facts = Facts()
    rules: list[Rule] = []
    commands: list[Command] = []
    labels: set[str] = set()
    sections: set[str] = set()
    facts.scripts = {}
    facts.slots, facts.fixed, facts.exclusions = {}, [], []
    name = None

    def classes(
        node: Node,
        parent: str | None = None,
    ) -> None:
        """
        Compile nested class declarations and their relationships.

        Parameters
        ----------
        node : Node
            Parsed declaration with its source location.
        parent : str, optional
            Name of the enclosing class.
        """
        nonlocal n
        for n in node.children:
            key = n.text.removeprefix('- ').removesuffix(':')
            n.check(
                re.fullmatch(ID, key) and (not n.children or n.text.endswith(':')),
                'expected class name',
            )
            if key in facts.declared:
                n.fail(
                    f'duplicate class {key}, use is_a for multiple parents'
                    f' (first declared on line {facts.class_lines[key]})',
                )
            facts.class_lines[key] = n.line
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

    def clause(
        label: str,
        body: tuple[Atom, ...],
        head: Atom,
        theorem: bool = False,
    ) -> None:
        """
        Append a named rule or theorem with its premises.

        Parameters
        ----------
        label : str
            Name used to identify the statement in reports.
        body : tuple
            Premise atoms in declaration order.
        head : tuple
            Conclusion of the Horn clause.
        theorem : bool, optional
            Whether to record a theorem rather than a rule.
        """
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
            facts.premise_lines[label] = n.line
            rules.append(r)

    def fact(
        a: Atom,
    ) -> None:
        """
        Register a ground assertion at the current source line.

        Parameters
        ----------
        a : tuple
            Predicate, subject, and object of the assertion.
        """
        n.check(not variables([a]), 'expected a ground fact')
        facts.setdefault(a, f'fact line {n.line}')

    def inheritance(
        child: str,
        parent: str,
        line: int | None = None,
    ) -> None:
        """
        Record a subclass relationship.

        Parameters
        ----------
        child : str
            Name of the subclass.
        parent : str
            Name of the enclosing class.
        line : int, optional
            Source row for the validated relationship in conflict reports.
        """
        n.check(re.fullmatch(REF, child) and re.fullmatch(REF, parent), 'invalid class')
        label = f'is_a({child},{parent})'
        if label not in labels:
            clause(label, (('isa', '?x', child),), ('isa', '?x', parent))
            if line is not None:
                facts.premise_lines[label] = line

    def named(
        label: str,
        body: tuple[Atom, ...],
        heads: tuple[Atom, ...],
    ) -> None:
        """
        Expand a named declaration with multiple conclusions.

        Parameters
        ----------
        label : str
            Name used to identify the statement in reports.
        body : tuple
            Premise atoms in declaration order.
        heads : sequence
            Conclusions sharing the same premises.
        """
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

    def prop(
        owner: str,
        key: str,
        value: str,
    ) -> None:
        """
        Associate a property value with its owner.

        Parameters
        ----------
        owner : str
            Entity or class that owns the property.
        key : str
            Lookup key in the current scope.
        value : object
            Value to check or convert.
        """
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

    if concepts:
        from . import concepts as concept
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
                        inheritance(row[0], row[1])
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
                for key, val, row_node in block.mapping():
                    grouped = val.startswith('[') and val.endswith(']')
                    for item in fields(val[1:-1]) if grouped else [val]:
                        if section == 'is_a':
                            inheritance(key, item, row_node.line)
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
                        projection = tuple(fields(data['select'][0]))
                        body = atoms(*data['where'])
                        n.check(
                            len(set(projection)) == len(projection)
                            and set(projection) <= variables(body),
                            'expected distinct bound variables',
                        )
                        commands.append(('select', Selection(projection, body, label)))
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
        obj: object,
    ) -> object:
        """
        Convert a logical record to its JSON representation.

        Parameters
        ----------
        obj : object
            Record encountered by the JSON encoder.

        Returns
        -------
        object
            JSON-compatible representation.
        """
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
    if isinstance(facts, Facts) and hasattr(facts, 'module'):
        return facts.module.format(table)
    out = [f'ontology: {name}']
    if implicit:
        out.extend(['version: 1', 'declarations: implicit'])

    section = partial(append_section, out)

    def mapping(
        title: str,
        columns: str,
        pairs: list[tuple[str, str]],
    ) -> None:
        """
        Emit a mapping in block or tabular form.

        Parameters
        ----------
        title : str
            Heading to display.
        columns : sequence
            Column names in table order.
        pairs : sequence
            Key and value rows for this section.

        Raises
        ------
        ValueError
            If the block is empty or a field is repeated or malformed.
        """
        if table:
            section(title + '{' + columns + '}', [f'{x},{y}' for x, y in pairs])
        else:
            groups: defaultdict[str, list[str]] = defaultdict(list)
            for x, y in pairs:
                groups[x].append(y)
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
    properties = dict.fromkeys(props)
    extra = []
    if table:
        section('has_a{class,property,value}', [','.join(row) for row in properties])
    else:
        groups: defaultdict[str, dict[str, str]] = defaultdict(dict)
        for cls, key, val in properties:
            if key in groups[cls]:
                extra.append((cls, key, val))
            else:
                groups[cls][key] = val
        section(
            'has_a',
            [
                line
                for cls, sub in groups.items()
                for line in [cls + ':', *(f'  {k}: {v}' for k, v in sub.items())]
            ],
        )
    theorems = [cmd[1] for cmd in commands if cmd[0] == 'theorem']
    labels = {r.name for r in rules} | {r.name for r in theorems}

    def unique(
        i: int,
    ) -> str:
        """
        Choose an unused label for a serialized command.

        Parameters
        ----------
        i : int
            Zero-based index in the current sequence.

        Returns
        -------
        str
            Label distinct from existing command names.
        """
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
        grouped: defaultdict[str, list[str]] = defaultdict(list)
        for x, y in memberships:
            grouped[y].append(x)
        section('instances', [f'{c}: [{', '.join(xs)}]' for c, xs in grouped.items()])
    section('facts', ['- ' + compact(a) for a in facts if a[0] != 'isa'])
    for kind, items in [('rules', explicit), ('theorems', theorems)]:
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
    section('proofs', ['- ' + compact(cmd[1]) for cmd in commands if cmd[0] == 'prove'])
    rows = []
    for i, query in enumerate(cmd[1] for cmd in commands if cmd[0] == 'select'):
        cols, conditions = query
        label = getattr(query, 'label', f'query_{i + 1}')
        rows.extend([f'{label}:', '  select: ' + ', '.join(cols), '  where:'])
        rows.extend('    - ' + compact(a) for a in conditions)
    section('queries', rows)
    result = '\n'.join(out)
    compile_native(result, scripts=True)
    return result


def typed_facts(
    facts: dict[Atom, str],
    message: str,
    attribute: str = 'module',
) -> Facts:
    """
    Require parsed facts with the metadata needed by a command.

    Parameters
    ----------
    facts : dict
        Ground facts from a parsed program.
    message : str
        Diagnostic for a program missing the required metadata.
    attribute : str, optional
        Metadata field required by the caller.

    Returns
    -------
    Facts
        Original facts with the required field.

    Raises
    ------
    ValueError
        If the program lacks the required metadata.
    """
    if not isinstance(facts, Facts) or not hasattr(facts, attribute):
        raise ValueError(message)
    return facts


# !SECTION
