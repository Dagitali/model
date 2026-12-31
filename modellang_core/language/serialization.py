"""
:mod:`modellang_core.language.serialization` module.

Render native source and the inspection representation of a program.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from functools import partial

from ..lexical import ID
from ..logic.horn import Atom, Program, Rule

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
        from ..logic.horn import opposite

        return '¬' + compact(opposite(a))
    p, x, y = a
    return f'{x} is_a {y}' if p == 'isa' else f'{x} has_a {p} {y}'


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


def render(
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
    return '\n'.join(out)


# !SECTION
