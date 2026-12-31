"""
:mod:`modellang_core.natural_language.concepts` module.

A reversible controlled-English fragment for local class descriptions.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..language.syntax import (
    CURRENT_HEADERS,
    compact,
    dump_ir,
    parse,
    source_level,
    tree,
    typed_facts,
)
from ..language.validation import validate_theory
from ..lexical import ID, NATURAL
from ..logic.horn import trace
from ..ontology.concepts import describe, names
from .translation import validate_program

# SECTION: CONSTANTS


PHRASES = {
    'is': 'is a',
    'implies': 'implies membership in',
    'equivalent_to': 'is equivalent to',
    'disjoint_with': 'is disjoint from',
}
VALUE = rf'(?:true|false|{NATURAL})'


# !SECTION


# SECTION: PROTECTED TYPE ALIASES


type _Declaration = dict[str, str | list[str] | dict[str, str]]


# !SECTION


# SECTION: FUNCTIONS


def decode(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Recover controlled English for a concept hierarchy.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        English text for the supported fragment.

    Raises
    ------
    ValueError
        If the source cannot be rendered without loss.
    """
    program = parse(source, path)
    header = getattr(program[1], 'schema', {}).get('version')
    if header not in CURRENT_HEADERS and source_level(header) != 17:
        raise ValueError('concept English requires a typed ontology')
    validate_program(program)
    name, facts, _, _ = program
    module = typed_facts(facts, 'concept English requires a typed ontology').module
    lines = []
    for key, _, block in tree(source).mapping():
        if key in {
            'version',
            'ontology',
            'facts',
            'prove',
            'proofs',
            'instances',
            'instance_of',
        }:
            continue
        if key == 'relations':
            for pred, _, node in block.mapping():
                fields = {k: v for k, v, _ in node.mapping()}
                if pred not in ('part_of', 'depends_on') or set(fields) != {
                    'domain',
                    'range',
                }:
                    raise ValueError('outside concept English: relation signature')
                lines.append(
                    f'Relation {pred} links {fields['domain']} to {fields['range']}.',
                )
            continue
        if key != 'classes':
            raise ValueError(f'outside concept English: {key}')
        for node in block.children:
            c = node.text.removeprefix('- ').removesuffix(':')
            lines.append(f'{c} is a class.')
            if not node.children:
                continue
            for k, v, n in node.mapping():
                if k in PHRASES:
                    lines.extend(
                        f'Every {c} {PHRASES[k]} {other}.' for other in names(v, n)
                    )
                elif k == 'iff':
                    lines.append(f'Membership in {c} is defined by its conditions.')
                elif k in ('has', 'where'):
                    for attr, val, _ in n.mapping():
                        lines.append(
                            f'Every {c} can have {attr} of type {val}.'
                            if k == 'has'
                            else f'Every {c} has {attr} {val}.',
                        )
                else:
                    raise ValueError(f'outside concept English: {k}')
    _, local, _, requests = module.program
    lines.extend(describe(a) + '.' for a in local)
    lines.extend(
        'Prove that ' + describe(request[1]) + '.'
        for request in requests
        if request[0] == 'prove'
    )
    result = '\n'.join(lines)
    if dump_ir(parse(encode(result, name))) != dump_ir(program):
        raise ValueError("concept English cannot preserve this program's meaning")
    return result


def encode(
    text: str,
    name: str = 'Example',
) -> str:
    """
    Compile a controlled concept hierarchy into MODEL.

    Parameters
    ----------
    text : str
        Controlled-language sentences to compile.
    name : str, optional
        Identifier for the generated ontology.

    Returns
    -------
    str
        Generated ontology text.

    Raises
    ------
    ValueError
        If the input or requested ontology name is invalid.
    """
    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    classes: dict[str, _Declaration] = {}
    relations: dict[str, tuple[str, str]] = {}
    rows: dict[str, list[str]] = {'facts': [], 'prove': []}

    def cls(
        key: str,
    ) -> tuple[str, _Declaration]:
        """
        Locate a class and its mutable declaration block.

        Parameters
        ----------
        key : str
            Lookup key in the current scope.

        Returns
        -------
        tuple
            Class key and its declaration mapping.
        """
        key = key[0].upper() + key[1:]
        return key, classes.setdefault(key, {})

    if not text.strip().endswith('.'):
        raise ValueError('expected a sentence ending with a period')
    for sentence in text.strip()[:-1].split('.'):
        s = ' '.join(sentence.split())
        if m := re.fullmatch(rf'({ID}) is a class', s):
            cls(m[1])
            continue
        if m := re.fullmatch(rf'Membership in ({ID}) is defined by its conditions', s):
            cls(m[1])[1]['iff'] = 'true'
            continue
        if m := re.fullmatch(
            rf'Relation (part_of|depends_on) links ({ID}) to ({ID})',
            s,
        ):
            pair = (cls(m[2])[0], cls(m[3])[0])
            if relations.setdefault(m[1], pair) != pair:
                raise ValueError('conflicting relation signature')
            continue
        if m := re.fullmatch(rf'Every ({ID}) (.+)', s):
            _, data = cls(m[1])
            tail = re.sub('^is an ', 'is a ', m[2])
            for k, phrase in PHRASES.items():
                if t := re.fullmatch(rf'{phrase} ({ID})', tail):
                    other, _ = cls(t[1])
                    values = data.setdefault(k, [])
                    assert isinstance(values, list)
                    if other not in values:
                        values.append(other)
                    break
            else:
                if t := re.fullmatch(
                    rf'can have ({ID}) of type (Natural|PositiveInteger|Boolean)',
                    tail,
                ):
                    field = 'has'
                elif t := re.fullmatch(rf'has ({ID}) ({VALUE})', tail):
                    field = 'where'
                else:
                    raise ValueError(f'unsupported class sentence: {s}')
                attributes = data.setdefault(field, {})
                assert isinstance(attributes, dict)
                if attributes.setdefault(t[1], t[2]) != t[2]:
                    raise ValueError(f'conflicting {field} values for {t[1]}')
            continue
        target = rows['prove' if s.startswith('Prove that ') else 'facts']
        s = s.removeprefix('Prove that ')
        if m := re.fullmatch(rf'({ID}) is an? ({ID})', s):
            c, _ = cls(m[2])
            target.append(f'{m[1]} is_a {c}')
        elif m := re.fullmatch(rf'({ID}) (is part of|depends on) ({ID})', s):
            pred = 'part_of' if m[2] == 'is part of' else 'depends_on'
            target.append(f'{m[1]} {pred} {m[3]}')
        elif m := re.fullmatch(rf'({ID}) has ({ID}) ({VALUE})', s):
            target.append(f'{m[1]} has_a {m[2]} {m[3]}')
        else:
            raise ValueError(f'unsupported concept sentence: {s}')
    lines = [f'ontology: {name}', 'version: 1', 'classes:']
    for c, data in classes.items():
        lines.append(f'  {c}:' if data else f'  - {c}')
        for key, value in data.items():
            if isinstance(value, dict):
                lines.append(f'    {key}:')
                lines.extend(f'      {k}: {v}' for k, v in value.items())
            else:
                if isinstance(value, list):
                    value = (
                        value[0] if len(value) == 1 else '[' + ', '.join(value) + ']'
                    )
                lines.append(f'    {key}: {value}')
    if relations:
        lines.append('relations:')
        for pred, (domain, range_name) in relations.items():
            lines.extend(
                [f'  {pred}:', f'    domain: {domain}', f'    range: {range_name}'],
            )
    for section, items in rows.items():
        if items:
            lines.append(section + ':')
            lines.extend('  - ' + item for item in items)
    result = '\n'.join(lines)
    validate_program(parse(result))
    return result


def reasons(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Explain concept deductions in English.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        Explanatory lines for the ontology.

    Raises
    ------
    ValueError
        If the ontology is invalid.
    """
    _, facts, rules, commands = parse(source, path)
    proof, _, _ = validate_theory(facts, rules)
    lines = []
    for command in commands:
        if command[0] != 'prove':
            continue
        a = command[1]
        if a not in proof:
            raise ValueError('no Horn derivation for ' + compact(a))
        for step in trace(proof, [a]):
            label, parents = proof[step]
            why = ' because ' + ' and '.join(map(describe, parents)) if parents else ''
            lines.append(f'{describe(step)}{why}. [{label}]')
    if not lines:
        raise ValueError('expected a ground proof request')
    return '\n'.join(lines)


# !SECTION
