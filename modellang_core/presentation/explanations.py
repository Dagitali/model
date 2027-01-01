"""
:mod:`modellang_core.presentation.explanations` module.

Explain replayed Horn proofs in text and LaTeX.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from .rendering import DOMAIN_PREFIXES, RELATIONAL_VERBS, complement, render

# SECTION: FUNCTIONS


def explain(
    d: dict[str, Any],
    level: str,
    latex: bool,
) -> str:
    """
    Present a proof at the requested detail level in text or LaTeX.

    Parameters
    ----------
    d : dict
        Replayed Horn derivation.
    level : str
        Requested detail level for the explanation.
    latex : bool
        Whether to emit LaTeX source.

    Returns
    -------
    str
        Explanation in the selected format.
    """

    def show(
        a: Sequence[str],
    ) -> str:
        """
        Describe an atom in readable form.

        Parameters
        ----------
        a : tuple
            Predicate, subject, and object of the assertion.

        Returns
        -------
        str
            Readable relationship or membership.
        """
        p, x, y = a
        predicate = p.removeprefix('¬')
        if level != 'formal' and (
            predicate.startswith(DOMAIN_PREFIXES)
            or predicate.rsplit('.', 1)[-1] in RELATIONAL_VERBS
        ):
            return render(
                (
                    p,
                    x.split('.')[-1].replace('_', ' '),
                    y.split('.')[-1].replace('_', ' '),
                ),
            )
        if p.startswith('¬'):
            value = show((p[1:], x, y))
            if level == 'formal':
                return '¬' + value
            return (
                value.replace(' is ', ' is not ', 1)
                if p == '¬isa'
                else value.replace(' has ', ' does not have ', 1)
            )
        if level == 'formal':
            return f'{y}({x})' if p == 'isa' else f'{p}({x}, {y})'

        def word(
            t: str,
        ) -> str:
            """
            Split a compound name into readable words.

            Parameters
            ----------
            t : str
                Qualified identifier to render as words.

            Returns
            -------
            str
                Readable words derived from the identifier.
            """
            return re.sub(
                r'(?<=[a-z])(?=[A-Z])',
                ' ',
                t.split('.')[-1].replace('_', ' '),
            ).lstrip('?')

        if p == 'isa':
            noun = word(y).lower()
            return f'{word(x)} is ' + complement(noun)
        return f'{word(x)} has {word(p)} {word(y)}'

    out = []
    for c in d['claims']:
        out.append('Goal — ' + show(c['goal']))
        start = d['facts'] + c['given']
        rows = start + [a for _, _, a in c['steps']]
        needed = {k for _, refs, _ in c['steps'] for k in refs} | {
            rows.index(c['goal']),
        }
        ids: dict[int, str] = {}
        for j, a in enumerate(rows):
            if j not in needed and j < len(start):
                continue
            ids[j] = str(len(ids) + 1)
            if j < len(start):
                text = ('Given ' if j < len(d['facts']) else 'Assume ') + show(a)
            else:
                r, refs, _ = c['steps'][j - len(start)]
                reason = r if level == 'formal' else r.split('.')[-1].replace('_', ' ')
                body, head = d['rules'][r]
                if (
                    level != 'formal'
                    and len(body) == 1
                    and body[0][0] == 'isa'
                    and body[0][1].startswith('?')
                    and body[0][1] == head[1]
                ):
                    cls = re.sub(
                        r'(?<=[a-z])(?=[A-Z])',
                        ' ',
                        body[0][2].split('.')[-1].replace('_', ' '),
                    ).lower()
                    reason = show(head).replace(
                        head[1][1:] + ' ',
                        'Every ' + cls + ' ',
                        1,
                    )
                    text = (
                        reason
                        + f'. Substitute {a[1].split('.')[-1]} for {head[1]} '
                        + '(universal instantiation). '
                        + f'From step {ids[refs[0]]}, '
                        + show(a)
                    )
                else:
                    text = (
                        'From '
                        + ', '.join(ids[k] for k in refs)
                        + ' by '
                        + reason
                        + ', '
                        + show(a)
                    )
            out.append(ids[j] + '. ' + text + '.')
        out.append('Therefore ' + show(c['goal']) + '.')
    if latex:
        return '\n'.join(
            [
                r'\documentclass{article}',
                r'\begin{document}',
                r'\section*{MODEL proof}',
                *['\n' + line.replace('_', r'\_').replace('—', '---') for line in out],
                r'\end{document}',
            ],
        )
    return '\n'.join(out)


# !SECTION
