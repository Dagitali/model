"""
:mod:`modellang_core.presentation.search` module.

Format structured search evidence for readers.
"""

from __future__ import annotations

from typing import Any

# SECTION: FUNCTIONS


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


# !SECTION
