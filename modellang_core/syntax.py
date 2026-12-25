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
from collections.abc import Iterator
from dataclasses import dataclass, field
from fractions import Fraction
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, Never, Self

from .logic import ID, Atom, Command, Program, Rule, legacy, variables
from .logic import parse_atom as read_atom

if TYPE_CHECKING:
    from .category import Category
    from .computer_science import Run
    from .meteorology import Reading
    from .modules import Module, Signature
    from .physics import Quantity

# SECTION: CONSTANTS


REF = rf'{ID}(?:\.{ID})?'
TERM = rf'(?:\?{ID}|{REF}|0|[1-9][0-9]*)'


SOURCE_VERSION = '1'
CURRENT_HEADERS = (SOURCE_VERSION, '0.1.0')


# !SECTION


# SECTION: FUNCTIONS (1 of 3)


def source_level(
    version: str | None,
) -> int:
    """
    Map a supported source header to its parser feature level.

    Parameters
    ----------
    version : str or None
        Version token, or None when the header is absent.

    Returns
    -------
    int
        Parser level, or zero for an unrecognized header.
    """
    if version in CURRENT_HEADERS:
        return 27
    if version and re.fullmatch(r'0[.](?:[2-9]|1[0-9]|2[0-7])(?:[.]0)?', version):
        return int(version.split('.')[1])
    return 0


def source_header(
    source: str,
) -> str | None:
    """
    Read the version header without shifting source positions.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    str or None
        Header value, or None if the declaration is absent.
    """
    match = re.search(r'(?m)^version *: *([^ #\n]+) *(?:#.*)?$', source)
    return match[1] if match else None


def document_level(
    source: str,
) -> int:
    """
    Select the parser for the document's declaration mode.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    int
        Parser level appropriate to this document.
    """
    header = source_header(source)
    if header == SOURCE_VERSION and re.search(
        r'(?m)^(?:declarations *: *implicit *(?:#.*)?$|ontology +\w+ *\.)',
        source,
    ):
        return 2
    return source_level(header)


def parse_atom(
    text: str,
) -> Atom:
    """
    Read an atom with MODEL references and terms.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Predicate, subject and object.
    """
    return read_atom(text, REF, TERM)


# !SECTION


# SECTION: DATA CLASSES


@dataclass
class Node:
    """
    Preserve a source line and its nested declarations during parsing.

    Attributes
    ----------
    line : int
        One-based source line number.
    text : str
        Content at this indentation level.
    children : list
        Nested declarations in source order.
    """

    line: int
    text: str
    children: list[Node] = field(default_factory=list)

    def check(
        self: Self,
        condition: object,
        message: str,
    ) -> None:
        """
        Report a failed syntax condition at this node's source line.

        Parameters
        ----------
        condition : object
            Condition required for the operation to proceed.
        message : str
            Diagnostic to report when the check fails.

        Raises
        ------
        ValueError
            If the supplied condition is false.
        """
        if not condition:
            self.fail(message)

    def fail(
        self: Self,
        message: str,
    ) -> Never:
        """
        Reject a declaration at its original source line.

        Parameters
        ----------
        message : str
            Diagnostic without a line prefix.

        Raises
        ------
        ValueError
            Always, with the offending line and diagnostic.
        """
        raise ValueError(f'line {self.line}: {message}')

    def leaf(self: Self) -> str:
        """
        Require a node without children and read its text.

        Returns
        -------
        str
            Text of the validated leaf.

        Raises
        ------
        ValueError
            If this node contains indented children.
        """
        self.check(not self.children, 'unexpected nested block')
        return self.text

    def mapping(self: Self) -> Iterator[tuple[str, str, Node]]:
        """
        Iterate over keys, inline values and child nodes.

        Yields
        ------
        tuple
            Field name, inline value and source node.

        Raises
        ------
        ValueError
            If the block is empty or a field is repeated or malformed.
        """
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


# !SECTION


# SECTION: FUNCTIONS (2 of 3)


def tree(
    source: str,
) -> Node:
    """
    Build an indentation tree with original source line numbers.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    Node
        Root node containing all top-level declarations.
    """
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
    text: str,
) -> list[str]:
    """
    Split a table header into trimmed field names.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    list
        Column names in source order.
    """
    return [s.strip() for s in text.split(',')]


def atom(
    text: str,
) -> Atom:
    """
    Parse a signed atom and validate its negation.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Atom with the requested polarity.

    Raises
    ------
    ValueError
        If the literal has invalid negation syntax.
    """
    text = ' '.join(text.split())
    if text.startswith(('¬', 'not ')):
        from .logic import opposite

        body = text.removeprefix('¬').strip() if text.startswith('¬') else text[4:]
        if body.startswith(('¬', 'not ')):
            raise ValueError('expected one negation per literal')
        return opposite(atom(body))
    if m := re.fullmatch(rf'({TERM}) is_a ({REF})', text):
        return 'isa', m[1], m[2]
    if m := re.fullmatch(rf'({TERM}) has_a ({REF}) ({TERM})', text):
        return parse_atom(f'{m[1]} has {m[2]} {m[3]}')
    if m := re.fullmatch(rf'({TERM}) ({REF}|⊆|∈) ({TERM})', text):
        x, p, y = m.groups()
        if p not in {'isa', 'has_a', 'is_a', 'has', 'is'}:
            return ({'⊆': 'subset_of', '∈': 'member_of'}.get(p, p), x, y)
    return parse_atom(text)


def atoms(
    text: str,
    node: Node,
) -> tuple[Atom, ...]:
    """
    Read a group of atoms from inline or nested syntax.

    Parameters
    ----------
    text : str
        Source text to interpret.
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    tuple
        Atoms in statement order.
    """
    if text:
        return tuple(atom(s) for s in re.split(r'\s+and\s+|∧', text))
    result = []
    for child in node.children:
        child.check(child.leaf().startswith('- '), 'expected - followed by an atom')
        result.append(atom(child.text[2:]))
    node.check(result, 'missing atom')
    return tuple(result)


# !SECTION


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
    exclusions: list[tuple[str, str]]
    has_biology: bool
    math_values: dict[str, Any]
    temporal_results: list[tuple[str, str, list[str]]]
    modal_results: list[dict[str, Any]]

    def __init__(self: Self) -> None:
        """Initialize the fact mapping and its source metadata."""
        super().__init__()
        self.declared: set[str] = set()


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


# SECTION: FUNCTIONS (3 of 3)


def compile_native(
    source: str,
    *,
    scripts: bool = False,
    concepts: bool = False,
) -> Program:
    """
    Compile native declarations, facts, rules and pending commands.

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
        Ontology name, ground facts, rules and commands.

    Raises
    ------
    ValueError
        If a header, section or statement is malformed.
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

    def fact(
        a: Atom,
    ) -> None:
        """
        Register a ground assertion at the current source line.

        Parameters
        ----------
        a : tuple
            Predicate, subject and object of the assertion.
        """
        n.check(not variables([a]), 'expected a ground fact')
        facts.setdefault(a, f'fact line {n.line}')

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
            rules.append(r)

    def inheritance(
        child: str,
        parent: str,
    ) -> None:
        """
        Record a subclass relationship.

        Parameters
        ----------
        child : str
            Name of the subclass.
        parent : str
            Name of the enclosing class.
        """
        n.check(re.fullmatch(REF, child) and re.fullmatch(REF, parent), 'invalid class')
        label = f'is_a({child},{parent})'
        if label not in labels:
            clause(label, (('isa', '?x', child),), ('isa', '?x', parent))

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


def compact(
    a: Atom,
) -> str:
    """
    Render an atom in compact MODEL syntax.

    Parameters
    ----------
    a : tuple
        Predicate, subject and object of the assertion.

    Returns
    -------
    str
        Inline spelling of the signed atom.
    """
    if a[0].startswith('¬'):
        from .logic import opposite

        return '¬' + compact(opposite(a))
    p, x, y = a
    return f'{x} is_a {y}' if p == 'isa' else f'{x} has_a {p} {y}'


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


# !SECTION
