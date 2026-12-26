"""
:mod:`tools.check_roadmap` module.

Fail the release when the roadmap still describes the previous version.
"""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from .release_version import public_version
else:
    from release_version import public_version

# SECTION: FUNCTIONS


def number(
    label: str,
) -> tuple[int, ...]:
    """
    Order candidates before the corresponding stable version.

    Parameters
    ----------
    label : str
        Public milestone version.

    Returns
    -------
    tuple of int
        Numeric sort key.
    """
    base, _, candidate = label.partition('-rc.')
    return (*map(int, base.split('.')), 0 if candidate else 1, int(candidate or 0))


def validate(
    text: str,
    version: str,
) -> None:
    """
    Compare ordered roadmap entries to package metadata.

    Parameters
    ----------
    text : str
        Complete roadmap Markdown.
    version : str
        Current implementation version.

    Raises
    ------
    ValueError
        If a milestone is stale, duplicated, missing, or out of order.
    """
    version = public_version(version)

    text = visible_markdown(text)
    sections = re.split(r'^## Planned Releases[ \t]*$', text, flags=re.I | re.M)
    if len(sections) != 2 or not re.search(
        r'^## Delivered Milestones[ \t]*$',
        sections[0],
        re.I | re.M,
    ):
        raise ValueError('ROADMAP.md needs delivered and planned sections')
    delivered, planned = sections
    label = r'\d+\.\d+\.\d+(?:-rc\.[1-9]\d*)?'
    rows = rf'(?m)^\| ({label})(?:–({label}))? \| [^|\n]+ \|'
    for row in text.splitlines():
        if re.match(r'^\| \d', row) and not re.match(rows, row):
            raise ValueError(f'Invalid roadmap row {row}')
    history = re.findall(rows, delivered)
    future = re.findall(rows, planned)
    if not history or history[-1][0] != version or history[-1][1]:
        raise ValueError(
            f'Record {version} as the latest delivered milestone in ROADMAP.md',
        )
    previous = None
    for first, last in history + future:
        if previous is not None and number(first) <= previous:
            raise ValueError(
                f'Duplicate, stale or unordered milestone {first} in ROADMAP.md',
            )
        previous = number(last or first)
        if previous < number(first):
            raise ValueError('Reversed milestone range in ROADMAP.md')
    # A concrete plan can precede assignment of a release number.
    plan = planned.split('\n## ', 1)[0]
    unscheduled = any(
        target.strip() == 'Unscheduled' and focus.strip() and example.strip()
        for target, focus, example in re.findall(
            r'^\|([^|\n]+)\|([^|\n]+)\|([^|\n]+)\|$',
            plan,
            re.M,
        )
    )
    if number(version)[0] == 0 and not future and not unscheduled:
        raise ValueError('Keep upcoming milestones in ROADMAP.md')


def visible_markdown(
    text: str,
) -> str:
    """
    Mask fenced examples while preserving offsets and line numbers.

    Parameters
    ----------
    text : str
        Markdown with normalized newlines.

    Returns
    -------
    str
        Structural view with backtick and tilde fences obscured.
    """
    fence = ''
    lines = text.split('\n')
    for index, line in enumerate(lines):
        if fence:
            if re.fullmatch(
                r' {0,3}' + fence[0] + '{' + str(len(fence)) + r',}[ \t]*',
                line,
            ):
                fence = ''
        elif opening := re.match(r' {0,3}(\x60{3,}|~{3,})', line):
            fence = opening[1]
        else:
            continue
        lines[index] = '\0' * len(line)
    return '\n'.join(lines)


# !SECTION
