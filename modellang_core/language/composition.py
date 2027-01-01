"""
:mod:`modellang_core.language.composition` module.

Compose temporary questions and edits without changing the source.
"""

from __future__ import annotations

import re

from ..kernel import require
from .source import tree

# SECTION: FUNCTIONS


def merge(
    source: str,
    fragment: str,
) -> str:
    """
    Merge new statements into native sections while retaining indentation.

    Parameters
    ----------
    source : str
        Source text to interpret.
    fragment : str
        New declarations to merge into the source.

    Returns
    -------
    str
        Updated ontology text with existing indentation preserved.
    """
    entries = list(tree(fragment).mapping())
    require(entries, 'empty edit')
    rows = source.splitlines()
    lines = fragment.splitlines()
    for i, (key, value, node) in enumerate(entries):
        require(
            not value and key not in ('ontology', 'version', 'namespace'),
            'use :replace for headers',
        )
        end = entries[i + 1][2].line - 1 if i + 1 < len(entries) else len(lines)
        body = lines[node.line : end]
        match = next(
            (
                j
                for j, line in enumerate(rows)
                if line.split('#')[0].strip() == key + ':' and not line.startswith(' ')
            ),
            None,
        )
        if match is None:
            rows.extend([key + ':', *body])
        else:
            pos = next(
                (
                    j
                    for j in range(match + 1, len(rows))
                    if rows[j].strip() and not rows[j].startswith((' ', '#'))
                ),
                len(rows),
            )
            rows[pos:pos] = body
    return '\n'.join(rows) + '\n'


def temporary(
    source: str,
    kind: str,
    arg: str,
) -> str:
    """
    Build a temporary MODEL section for a conversational query.

    Parameters
    ----------
    source : str
        Source text to interpret.
    kind : str
        Category of declaration or operation.
    arg : str
        Argument following the operation name.

    Returns
    -------
    str
        Source fragment for the temporary operation.

    Raises
    ------
    ValueError
        If the temporary question is malformed.
    """
    label = 'repl_query'
    while label in source:
        label += '_'
    if kind == 'prove':
        section = 'prove' if re.search(r'(?m)^prove\s*:', source) else 'proofs'
        return f'{section}:\n  - {arg}'
    if kind == 'theorem':
        given, goal = arg.split(' ⇒ ')
        arg = f'?x where {given} ∧ {goal}'
    match = re.fullmatch(r'(.+?)\s+where\s+(.+)', arg, re.I)
    if not match:
        raise ValueError('use :select ?x where ?x is_a Square')
    return f'queries:\n  {label}:\n    select: {match[1]}\n    where: {match[2]}'


# !SECTION
