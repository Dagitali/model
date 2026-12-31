"""
:mod:`modellang_core.language.native` module.

Compile block and table declarations into native program records.
"""

from __future__ import annotations

import re

from ..lexical import ID, REF
from ..logic.horn import Atom, Command, Program, Rule, variables
from .records import Facts, Selection
from .serialization import render
from .source import (
    SOURCE_VERSION,
    Node,
    atom,
    atoms,
    fields,
    parse_atom,
    source_header,
    source_level,
    tree,
)

# SECTION: FUNCTIONS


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
        from ..ontology import concepts as concept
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
    facts = program[1]
    if isinstance(facts, Facts) and hasattr(facts, 'module'):
        module = facts.module
        if module.minor >= 17:
            return module.format(table)
        body = serialize(
            module.program,
            table,
            structured=module.minor >= 4,
            implicit=False,
        )
        return module.with_extensions(body)
    result = render(program, table, structured=structured, implicit=implicit)
    compile_native(result, scripts=True)
    return result


# !SECTION
