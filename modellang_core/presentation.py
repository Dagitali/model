"""
:mod:`modellang_core.presentation` module.

Render Horn derivations and bounded proof search reports.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from .rendering import DOMAIN_PREFIXES, RELATIONAL_VERBS, complement, render

# SECTION: FUNCTIONS


def display_analogy(
    report: dict[str, Any],
) -> None:
    """
    Print the mapping and its verification results.

    Parameters
    ----------
    report : dict
        Verification or analysis results.
    """
    print(
        f'{report['mapping_status']} mapping {report['source']['namespace']} → {report['target']['namespace']}',
    )
    for item in report['obligations']:
        print(f'  {item['status']} {item['kind']} {item['translated']}')
    for row in report['transfers']:
        print(f'{row['status']} {row['name']} {row['translated']}')
        if row['reasons']:
            print('  ' + ', '.join(row['reasons']))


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
    level : object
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
                        + f'. Substitute {a[1].split('.')[-1]} for {head[1]} (universal instantiation). '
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


def format_search(
    row: dict[str, Any],
) -> str:
    """
    Format one search result without changing its replay evidence.

    Parameters
    ----------
    row : dict
        Outcome and steps for one search goal.

    Returns
    -------
    str
        Terminal text without a trailing newline.
    """
    checks = row['checks']
    unit = 'check' if checks == 1 else 'checks'
    lines = [
        f'{row['status']} {row['kind']} {row['name']}',
        f'  Search — {row['method']}, {checks} solver {unit}, '
        f'{len(row['selected'])} of {row['available']} premises used',
    ]
    if row['reason']:
        lines.append('  ' + row['reason'])
    if row.get('explanation'):
        lines.append('  ' + row['explanation'])

    def readable(
        text: str,
    ) -> str:
        """
        Rewrite solver syntax for readable proof output.

        Parameters
        ----------
        text : str
            Source text to interpret.

        Returns
        -------
        str
            Readable form of the solver expression.
        """
        for prefix in ('class:', 'predicate:', 'individual:'):
            text = text.replace(prefix, '')
        return text

    previous: list[str] = []
    for step in row['steps']:
        if step.get('assumptions') and step['assumptions'] != previous:
            lines.append('  Assume ' + readable(', '.join(step['assumptions'])))
        previous = step.get('assumptions', [])
        lines.append(
            '  '
            + (step['id'] + ' ' if 'id' in step else '')
            + step['role']
            + ' — '
            + readable(step['claim']),
        )
        lines.append(
            '    Using ' + (', '.join(step['using']) or 'logic and arithmetic'),
        )
    return '\n'.join(lines)


def lean(
    d: dict[str, Any],
) -> str:
    """
    Render a replayed derivation as Lean source.

    Parameters
    ----------
    d : dict
        Replayed Horn derivation.

    Returns
    -------
    str
        Lean source for the proof.
    """
    lines = [
        '-- Generated by MODEL. Every premise is an explicit parameter.',
        'namespace MODEL',
    ]
    for i, c in enumerate(d['claims']):
        start = d['facts'] + c['given']
        refs = {j for _, js, _ in c['steps'] for j in js}
        rows = start + [a for _, _, a in c['steps']]
        last = rows.index(c['goal'])
        refs.add(last)
        used = [j for j in range(len(start)) if j in refs or j >= len(d['facts'])]
        rules = {key: d['rules'][key] for key, _, _ in c['steps']}
        atoms = (
            [rows[j] for j in used]
            + [c['goal']]
            + [a for body, h in rules.values() for a in body + [h]]
        )

        def pred(
            a: Sequence[str],
        ) -> str:
            """
            Form the Lean predicate name for an atom.

            Parameters
            ----------
            a : tuple
                Predicate, subject, and object of the assertion.

            Returns
            -------
            str
                Predicate identifier for the Lean declaration.
            """
            p = a[0].removeprefix('¬')
            return 'class_' + a[2] if p == 'isa' else 'property_' + p

        def args(
            a: Sequence[str],
        ) -> Sequence[str]:
            """
            Select the term arguments for the predicate.

            Parameters
            ----------
            a : tuple
                Predicate, subject, and object of the assertion.

            Returns
            -------
            tuple
                Terms required by this predicate.
            """
            return a[1:2] if a[0].removeprefix('¬') == 'isa' else a[1:]

        def variables(
            atoms: list[list[Any]],
        ) -> list[str]:
            """
            Collect distinct proof variables in stable order.

            Parameters
            ----------
            atoms : sequence
                Atoms in the current clause.

            Returns
            -------
            list
                Variable names in deterministic order.
            """
            return sorted({x for a in atoms for x in args(a) if x.startswith('?')})

        def token(
            x: str,
        ) -> str:
            """
            Encode a MODEL variable as a Lean identifier.

            Parameters
            ----------
            x : str
                Variable or constant used in the proof.

            Returns
            -------
            str
                Lean variable name.
            """
            return 'v_' + x[1:]

        # Number names to avoid collisions between namespaces and local underscores.
        names = {
            x: f'm{j}_' + x.replace('.', '_')
            for j, x in enumerate(
                sorted(
                    {pred(a) for a in atoms}
                    | {x for a in atoms for x in args(a) if not x.startswith('?')},
                ),
            )
        }

        def term(
            x: str,
            names: dict[str, str] = names,
        ) -> str:
            """
            Resolve a proof term to its local Lean name.

            Parameters
            ----------
            x : str
                Variable or constant used in the proof.
            names : dict, optional
                Local names assigned to proof terms.

            Returns
            -------
            str
                Local binding or generated variable name.
            """
            return names[x] if x in names else token(x)

        def prop(
            a: Sequence[str],
        ) -> str:
            """
            Render a signed proposition in Lean syntax.

            Parameters
            ----------
            a : tuple
                Predicate, subject, and object of the assertion.

            Returns
            -------
            str
                Proposition with its original polarity.
            """
            value = 'p_' + term(pred(a)) + ' ' + ' '.join(map(term, args(a)))
            return '(¬ ' + value + ')' if a[0].startswith('¬') else value

        lines.extend(['', '-- ' + c['name'], f'theorem claim{i} (D : Type)'])
        for p, n in sorted({(pred(a), len(args(a))) for a in atoms}):
            lines.append(f'    (p_{term(p)} : ' + 'D → ' * n + 'Prop)')
        for x in sorted({x for a in atoms for x in args(a) if not x.startswith('?')}):
            lines.append(f'    ({term(x)} : D)')
        for j, (key, (body, h)) in enumerate(rules.items()):
            vs = variables(body)
            prefix = '∀ ' + ' '.join(term(x) for x in vs) + ' : D, ' if vs else ''
            lines.append('    -- ' + key)
            lines.append(
                f'    (r{j} : ' + prefix + ' → '.join(map(prop, body + [h])) + ')',
            )
        for x in variables(c['given']):
            lines.append(f'    ({term(x)} : D)')
        for j in used:
            lines.append(f'    (h{j} : {prop(rows[j])})')
        lines.append(f'    : {prop(c['goal'])} := by')
        for j, (key, js, a) in enumerate(c['steps'], len(start)):
            env = {
                t: x
                for pattern, k in zip(rules[key][0], js, strict=False)
                for t, x in zip(pattern, rows[k], strict=False)
                if t.startswith('?')
            }
            params = [term(env[x]) for x in sorted(env)] + [f'h{k}' for k in js]
            lines.append(
                f'  have h{j} : {prop(a)} := r{list(rules).index(key)} '
                + ' '.join(params),
            )
        lines.append(f'  exact h{last}')
    return '\n'.join(lines + ['', 'end MODEL'])


# !SECTION
