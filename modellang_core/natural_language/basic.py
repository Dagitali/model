"""
:mod:`modellang_core.natural_language.basic` module.

Encode and decode simple controlled English without a terminal client.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..language.syntax import parse
from ..lexical import HORN_TERM, ID
from ..logic.horn import Atom
from ..presentation.rendering import ADJECTIVES, RELATIONAL_VERBS, complement

# SECTION: FUNCTIONS


def decode(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Render the simple controlled English subset.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        Statements and questions in English.

    Raises
    ------
    ValueError
        If the program exceeds the supported subset.
    """
    _, facts, rules, commands = parse(source, path)

    if hasattr(facts, 'module'):
        raise ValueError('typed schemas exceed the controlled English subset')

    def phrase(
        atom: Atom,
    ) -> str:
        """
        Render an atomic predicate as an English verb phrase.

        Parameters
        ----------
        atom : tuple
            Predicate, subject, and object of the assertion.

        Returns
        -------
        str
            Text suitable for inclusion in a sentence.
        """
        p, x, y = atom
        if p == 'isa' and y.lower() in ADJECTIVES:
            return f'is {y}'
        if p in RELATIONAL_VERBS:
            return f'{p} {y}'
        return f'is {complement(y)}' if p == 'isa' else f'has {p} {y}'

    lines = [f'{a[1]} {phrase(a)}.' for a in facts]
    for r in rules:
        p, x, y = r.body[0]
        if (
            len(r.body) != 1
            or p != 'isa'
            or not x.startswith('?')
            or r.head[1] != x
            or r.head[2].startswith('?')
        ):
            raise ValueError(f'{r.name} exceeds the English subset')
        lines.append(f'Every {y} {phrase(r.head)}.')
    for command in commands:
        if command[0] != 'prove':
            raise ValueError('only ground questions have English translations')
        a = command[1]
        p, x, y = a
        if p in RELATIONAL_VERBS:
            lines.append(f'Does {x} {RELATIONAL_VERBS[p]} {y}?')
            continue
        lines.append(
            f'Is {x} {phrase(a)[3:]}?' if p == 'isa' else f'Does {x} have {p} {y}?',
        )
    return '\n'.join(lines)


def encode(
    source: str,
    name: str,
) -> str:
    """
    Compile simple English facts, rules, and questions.

    Parameters
    ----------
    source : str
        One supported sentence per line.
    name : str
        Identifier for the legacy ontology.

    Returns
    -------
    str
        Period-terminated legacy source.

    Raises
    ------
    ValueError
        If a sentence or the ontology name is unsupported.
    """
    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    from .passages import ADJECTIVE, THIRD_PERSON, concept

    lines = [f'ontology {name}.', 'version: 1']
    for n, raw in enumerate(source.splitlines(), 1):
        s = ' '.join(raw.split())
        if not s:
            continue
        if m := re.fullmatch(rf'Every ({ID}) is (?:a|an) ({ID})\.', s):
            a, b = m.groups()
            out = f'rule english_{n}: if ?x is a {a} then ?x is a {b}.'
        elif m := re.fullmatch(rf'Every ({ID}) has ({ID}) ({HORN_TERM})\.', s):
            a, p, y = m.groups()
            out = f'rule english_{n}: if ?x is a {a} then ?x has {p} {y}.'
        elif m := re.fullmatch(rf'Is ({HORN_TERM}) (?:a|an) ({ID})\?', s):
            out = f'prove {m[1]} is a {m[2]}.'
        elif m := re.fullmatch(rf'Does ({HORN_TERM}) have ({ID}) ({HORN_TERM})\?', s):
            out = f'prove {m[1]} has {m[2]} {m[3]}.'
        elif re.fullmatch(
            rf'{HORN_TERM} (?:is (?:a|an) {ID}|has {ID} {HORN_TERM})\.',
            s,
        ):
            out = s.replace(' is an ', ' is a ')
        elif m := re.fullmatch(rf'All ({ID}) are ({ID})\.', s):
            a, b = (concept(word, True) for word in m.groups())
            if m[1].islower():
                a = a.lower()
            if m[2].islower():
                b = b.lower()
            out = f'rule english_{n}: if ?x is a {a} then ?x is a {b}.'
        elif m := re.fullmatch(rf'Every ({ID}) is ({ADJECTIVE})\.', s, re.I):
            out = f'rule english_{n}: if ?x is a {m[1]} then ?x is a {m[2]}.'
        elif m := re.fullmatch(rf'Is ({ID}) ({ADJECTIVE})\?', s, re.I):
            out = f'prove {m[1]} is a {m[2]}.'
        elif m := re.fullmatch(rf'({ID}) is ({ADJECTIVE})\.', s, re.I):
            out = f'{m[1]} is a {m[2]}.'
        elif (m := re.fullmatch(rf'({ID}) ({ID}) ({ID})\.', s)) and m[
            2
        ] in RELATIONAL_VERBS:
            out = f'{m[1]} has {m[2]} {m[3]}.'
        elif (m := re.fullmatch(rf'Does ({ID}) ({ID}) ({ID})\?', s)) and m[
            2
        ] in THIRD_PERSON:
            out = f'prove {m[1]} has {THIRD_PERSON[m[2]]} {m[3]}.'
        else:
            raise ValueError(f'line {n}: unsupported English sentence')
        if '?' in s.rstrip('?'):
            raise ValueError(f'line {n}: variables are not English names')
        lines.append(out)
    result = '\n'.join(lines)
    parse(result)
    return result


# !SECTION
