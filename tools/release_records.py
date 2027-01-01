"""
:mod:`tools.release_records` module.

Derive public indexes from dated release notes without inferring evidence.
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from textwrap import fill
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING or __package__:
    from .check_roadmap import number, validate, visible_markdown
    from .prepare_release import apply_changes
else:
    from check_roadmap import number, validate, visible_markdown
    from prepare_release import apply_changes

# SECTION: CONSTANTS

NUMBER = r'(?:0|[1-9][0-9]*)'
STABLE = rf'{NUMBER}\.{NUMBER}\.{NUMBER}'
VERSION = rf'{STABLE}(?:-rc\.[1-9][0-9]*)?'

DAY = r'[0-9]{4}-[0-9]{2}-[0-9]{2}'
PROSE = r'[^\n]+(?:\n(?![-#|<\x00\[])[^\n]+)*'

ARCHIVE = 'docs/releases/README.md'
CHANGELOG = 'CHANGELOG.md'
ROADMAP = 'ROADMAP.md'
README = 'README.md'

# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Note:
    """Hold the only authored fields that appear in generated indexes."""

    version: str
    day: str
    summary: str

    @property
    def anchor(self: Self) -> str:
        """
        Format the GitHub fragment for an unlinked changelog heading.

        Returns
        -------
        str
            Version and date without brackets or periods.
        """
        return f'{self.version.replace('.', '')}---{self.day}'


# !SECTION


# SECTION: FUNCTIONS


def check_dates(
    pages: dict[str, str],
    dates: dict[str, str],
    *,
    repair: bool = False,
) -> None:
    """
    Check existing records and proposed changes against the dated notes.

    Parameters
    ----------
    pages : dict
        Public Markdown indexes.
    dates : dict
        Authored date for each release.
    repair : bool, optional
        Defer duplicate checks until identical entries have been removed.

    Raises
    ------
    ValueError
        If an index repeats a version or disagrees with the note.
    """
    pages = {name: visible_markdown(text) for name, text in pages.items()}
    contents = pages[CHANGELOG].partition('\n## Unreleased')[0].splitlines()
    if not repair and contents.count('- [Unreleased](#unreleased)') != 1:
        raise ValueError('Expected one Unreleased link in CHANGELOG.md contents')
    for name, pattern in (
        (CHANGELOG, rf'^## \[v?({VERSION})\] - ({DAY})$'),
        (ARCHIVE, rf'^- \[MODEL v({VERSION})\] — ({DAY})\.'),
        (CHANGELOG, rf'^- \[\\\[({VERSION})\\\] - ({DAY})\]'),
        (README, rf'^\[MODEL v({VERSION})\] — ({DAY})\.'),
    ):
        seen: dict[str, int] = {}
        for line, text in enumerate(pages[name].splitlines(), 1):
            match = re.match(pattern, text)
            if not match:
                continue
            version, day = match.groups()
            if not repair and version in seen:
                raise ValueError(
                    f'Duplicate version {version} in {name} '
                    f'at lines {seen[version]} and {line}',
                )
            if dates.get(version) != day:
                raise ValueError(
                    f'Conflicting date or missing note for {version} in {name}',
                )
            seen[version] = line


def read_notes(
    root: Path,
    dates: dict[str, str],
) -> list[Note]:
    """
    Read dated introductions and retain earlier notes as historical records.

    Parameters
    ----------
    root : Path
        Repository root.
    dates : dict
        Version dates shared by all indexes.

    Returns
    -------
    list of Note
        Managed releases in ascending version order.

    Raises
    ------
    ValueError
        If the title, date, filename, or plain-text summary is ambiguous.
    """
    notes = []
    for path in sorted((root / ARCHIVE).parent.glob('v*.md')):
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f'Invalid release path {path.name}')
        text = visible_markdown(path.read_text(encoding='utf8'))
        titles = re.findall(rf'^# MODEL v({VERSION})$', text, re.M)
        if len(titles) != 1 or titles[0] in dates or path.name != f'v{titles[0]}.md':
            raise ValueError(f'Duplicate or invalid release version in {path.name}')
        version = titles[0]
        intro = text.partition(f'# MODEL v{version}')[2].strip().split('\n\n', 1)[0]

        # Restore sentence spacing at hard wraps without changing inline prose.
        intro = re.sub(r'(?<=[.!?])\n', '  ', intro).replace('\n', ' ')
        legacy = re.match(
            rf'(?:Released on|Initial release · Tagged on) ({DAY})\.',
            intro,
        )
        if legacy:
            dates[version] = date.fromisoformat(legacy[1]).isoformat()
            continue
        match = re.fullmatch(rf'({DAY}) — ([^|<>\[\]\n]+)', intro)
        if not match or not match[2].strip():
            raise ValueError(f'Expected YYYY-MM-DD — summary in {path.name}')
        for heading in (
            'Highlights',
            'Compatibility and Configuration',
            'Validation',
            'Deployment and Rollback',
        ):
            if text.splitlines().count(f'## {heading}') != 1:
                raise ValueError(f'Expected one {heading} section in {path.name}')
        dates[version] = date.fromisoformat(match[1]).isoformat()
        notes.append(Note(version, dates[version], match[2].strip()))
    return sorted(notes, key=lambda note: number(note.version))


def render_records(
    root: Path,
    current: str,
    *,
    write: bool = False,
    check: bool = False,
) -> None:
    """
    Validate every release identity before displaying or applying the diff.

    Parameters
    ----------
    root : Path
        Repository root.
    current : str
        Public project version.
    write : bool, optional
        Apply validated changes.
    check : bool, optional
        Reject stale records without printing a diff.

    Raises
    ------
    ValueError
        If versions, dates, or managed sections disagree.
    """
    before = {
        name: (root / name).read_bytes().decode()
        for name in (ARCHIVE, CHANGELOG, ROADMAP, README)
    }
    pages = {name: text.replace('\r\n', '\n') for name, text in before.items()}
    dates: dict[str, str] = {}
    notes = read_notes(root, dates)
    if not notes or notes[-1].version != current:
        raise ValueError(f'Expected a dated note for latest project version {current}')
    check_dates(pages, dates, repair=not check)
    pages[CHANGELOG] = update_changelog(pages[CHANGELOG], notes)
    pages[ARCHIVE] = update_archive(pages[ARCHIVE], notes)
    pages[README] = update_readme(pages[README], notes[-1])
    pages[ROADMAP] = update_roadmap(pages[ROADMAP], notes)
    for name in (ARCHIVE, CHANGELOG, ROADMAP):
        prefix = '' if name == ARCHIVE else 'docs/releases/'
        pages[name] = update_entries(
            pages[name],
            rf'^\[MODEL v({VERSION})\]: [^\n]+',
            {
                n.version: f'[MODEL v{n.version}]: {prefix}v{n.version}.md'
                for n in sorted(notes, key=lambda n: f'v{n.version}.md')
            },
            f'{name} release references',
        )
    pages[ARCHIVE] = update_entries(
        pages[ARCHIVE],
        rf'^\[changes for v({VERSION})\]: [^\n]+',
        {
            n.version: f'[changes for v{n.version}]: ../../CHANGELOG.md#{n.anchor}'
            for n in sorted(notes, key=lambda n: n.anchor)
        },
        'archive changelog references',
    )
    versions = re.findall(
        rf'^\| ({VERSION}) \|',
        visible_markdown(pages[ROADMAP]),
        re.M,
    )
    if len(versions) != len(set(versions)):
        raise ValueError('Duplicate version in ROADMAP.md')
    check_dates(pages, dates)
    validate(pages[ROADMAP], current)
    for name, text in before.items():
        if '\r\n' in text:
            pages[name] = pages[name].replace('\n', '\r\n')
    if check:
        for name in pages:
            if pages[name] != before[name]:
                raise ValueError(
                    f'Stale {name}. Run tools/release_policy.py sync-records',
                )
        return
    apply_changes(root, before, pages, write=write, label='records')


def replace_one(
    text: str,
    pattern: str,
    replacement: str,
    label: str,
) -> str:
    """
    Replace a single recognizable summary or reference.

    Parameters
    ----------
    text : str
        Markdown document or section.
    pattern : str
        Pattern identifying the complete field.
    replacement : str
        New field value.
    label : str
        Diagnostic name.

    Returns
    -------
    str
        Text with one substitution.

    Raises
    ------
    ValueError
        If the expected field is absent or repeated.
    """
    matches = list(re.finditer(pattern, visible_markdown(text), re.M))
    if len(matches) != 1:
        raise ValueError(f'Expected one {label}')
    match = matches[0]
    return text[: match.start()] + replacement + text[match.end() :]


def section(
    text: str,
    title: str,
) -> tuple[int, int]:
    """
    Locate the body of a unique second-level heading.

    Parameters
    ----------
    text : str
        Markdown document.
    title : str
        Required heading text.

    Returns
    -------
    tuple of int
        Start and end offsets in the original document.

    Raises
    ------
    ValueError
        If the heading is absent or ambiguous.
    """
    view = visible_markdown(text)
    headings = list(re.finditer(rf'^## {re.escape(title)}[ \t]*$', view, re.M))
    if len(headings) != 1:
        raise ValueError(f'Expected one section titled {title}')
    start = headings[0].end()
    end = re.compile(r'^#{1,2} ', re.M).search(view, start)
    return start, end.start() if end else len(text)


def update_archive(
    text: str,
    notes: list[Note],
) -> str:
    """
    Place dated entries under their matching major and minor series.

    Parameters
    ----------
    text : str
        Release archive.
    notes : list of Note
        Managed releases in ascending version order.

    Returns
    -------
    str
        Archive with updated navigation and summaries.

    Raises
    ------
    ValueError
        If an existing series has lost its heading or contents link.
    """
    series: dict[str, dict[str, str]] = {}
    width = 100
    for note in reversed(notes):
        group = note.version.partition('-')[0].rsplit('.', 1)[0]
        entry = fill(
            f'- [MODEL v{note.version}] — {note.day}.  {note.summary}  See',
            width=width,
            subsequent_indent='  ',
            break_long_words=False,
            break_on_hyphens=False,
        )
        # Keep the Markdown reference and its punctuation on one line.
        link = f'[changes for v{note.version}].'
        last_line = entry.rpartition('\n')[2]
        separator = ' ' if len(last_line) + 1 + len(link) <= width else '\n  '
        series.setdefault(group, {})[note.version] = entry + separator + link
    boundary, _ = section(text, 'Reading the Records')
    index = text[:boundary]
    for group, entries in reversed(series.items()):
        title = f'{group} Series'
        view = visible_markdown(index)
        if f'## {title}' not in view.splitlines():
            if f'- [{title}]' in view or f'- [MODEL v{group}.' in view:
                raise ValueError(f'Missing {title} heading')
            first = re.search(r'^## \d+\.\d+ Series$', view, re.M)
            if not first:
                raise ValueError('Missing archive series')
            body = '\n'.join(entries.values())
            index = (
                index[: first.start()]
                + f'## {title}\n\n{body}\n\n'
                + index[first.start() :]
            )
        else:
            start, end = section(index, title)
            if f'- [{title}]' not in view[:start]:
                raise ValueError(f'Missing {title} contents link')
            body = update_entries(
                index[start:end],
                rf'^- \[MODEL v({VERSION})\] — {DAY}\. [^\n]*'
                r'(?:\n  [^\n]*)*?\[changes\s+for\s+v\1\]\.$',
                entries,
                title,
            )
            index = index[:start] + body + index[end:]
    contents = update_entries(
        index,
        r'^- \[(\d+\.\d+) Series\]\(#[^)\n]+\)$',
        {
            group: f'- [{group} Series](#{group.replace('.', '')}-series)'
            for group in series
        },
        'archive contents',
    )
    return contents + text[boundary:]


def update_changelog(
    text: str,
    notes: list[Note],
) -> str:
    """
    Refresh the contents and dated introductions while retaining detail.

    Parameters
    ----------
    text : str
        Changelog including pending and historical changes.
    notes : list of Note
        Managed releases in ascending version order.

    Returns
    -------
    str
        Updated changelog.
    """
    start, end = section(text, 'Unreleased')
    links = {'Unreleased': '- [Unreleased](#unreleased)'}
    links.update(
        {
            n.version: f'- [\\[{n.version}\\] - {n.day}](#{n.anchor})'
            for n in reversed(notes)
        },
    )
    contents = update_entries(
        text[:start],
        rf'^- \[(?:\\\[)?(Unreleased|{VERSION})(?:\\\] - {DAY})?\]\(#[^) \n]+\)$',
        links,
        'changelog contents',
    )
    history = update_entries(
        text[end:],
        rf'^## \[({VERSION})\] - {DAY}\n\n\[MODEL v\1\] — {PROSE}',
        {
            n.version: f'## [{n.version}] - {n.day}\n\n'
            + fill(
                f'[MODEL v{n.version}] — {n.summary}',
                width=100,
                break_long_words=False,
                break_on_hyphens=False,
            )
            for n in reversed(notes)
        },
        'changelog introductions',
        separator='\n\n',
    )
    return contents + text[start:end] + history


def update_entries(
    text: str,
    pattern: str,
    entries: dict[str, str],
    label: str,
    *,
    separator: str = '\n',
) -> str:
    """
    Refresh keyed Markdown entries and insert new releases in order.

    Parameters
    ----------
    text : str
        Document or section to edit.
    pattern : str
        Structural pattern with the entry key in its first group.
    entries : dict
        Ordered generated entries keyed by version or label.
    label : str
        Diagnostic name of the index.
    separator : str, optional
        Delimiter for newly inserted entries.

    Returns
    -------
    str
        Updated text with intervening authored content preserved.

    Raises
    ------
    ValueError
        If no insertion point exists or existing entries are ambiguous.
    """
    keys = list(entries)
    positions = {key: i for i, key in enumerate(keys)}
    last = 0
    edits: list[tuple[int, int, str]] = []
    seen: dict[str, str] = {}
    cursor = 0
    for match in re.finditer(pattern, visible_markdown(text), re.M):
        key = match[1]
        if key not in entries:
            continue
        if key in seen:
            if seen[key] != match[0] or match[0] != entries[key]:
                raise ValueError(f'Duplicate version {key} in {label}')
            end = match.end()
            if text.startswith(separator, end):
                end += len(separator)
            edits.append((match.start(), end, ''))
            continue
        seen[key] = match[0]
        index = positions[key]
        if index < cursor:
            raise ValueError(f'Unordered entries in {label}')
        replacement = separator.join(entries[k] for k in keys[cursor : index + 1])
        last = len(edits)
        edits.append((match.start(), match.end(), replacement))
        cursor = index + 1
    if not seen:
        raise ValueError(f'Missing {label}')
    if cursor < len(keys):
        start, end, value = edits[last]
        extra = separator.join(entries[k] for k in keys[cursor:])
        edits[last] = (start, end, value + separator + extra)
    for start, end, value in reversed(edits):
        text = text[:start] + value + text[end:]
    return text


def update_readme(
    text: str,
    note: Note,
) -> str:
    """
    Refresh the release summary, note link, and badge.

    Parameters
    ----------
    text : str
        Project README.
    note : Note
        Latest release.

    Returns
    -------
    str
        Updated README.
    """
    start, end = section(text, 'Release Status')
    summary = replace_one(
        text[start:end],
        rf'^\[MODEL v{VERSION}\] — {DAY}\. {PROSE}',
        fill(
            f'[MODEL v{note.version}] — {note.day}.  {note.summary}',
            width=100,
            break_long_words=False,
            break_on_hyphens=False,
        ),
        'README release summary',
    )
    text = replace_one(
        text[:start] + summary + text[end:],
        rf'^\[MODEL v{VERSION}\]: [^\n]+',
        f'[MODEL v{note.version}]: docs/releases/v{note.version}.md',
        'README release reference',
    )
    return replace_one(
        text,
        r'^\[release badge\]: [^\n]+',
        '[release badge]: https://img.shields.io/badge/release-'
        f'{note.version.replace('-', '--')}-blue.svg',
        'release badge',
    )


def update_roadmap(
    text: str,
    notes: list[Note],
) -> str:
    """
    Update the version table in Delivered Milestones only.

    Parameters
    ----------
    text : str
        Public roadmap.
    notes : list of Note
        Managed releases in ascending version order.

    Returns
    -------
    str
        Roadmap with updated milestones.

    Raises
    ------
    ValueError
        If the milestone table is absent or ambiguous.
    """
    start, end = section(text, 'Delivered Milestones')
    tables = list(
        re.finditer(
            r'^\| Version \| Capability \| Reference \|\n(?:\|[^\n]+\|\n?)+',
            visible_markdown(text[start:end]),
            re.M,
        ),
    )
    if len(tables) != 1:
        raise ValueError('Expected one delivered milestone table')
    table = tables[0]
    rows = update_entries(
        table[0],
        rf'^\| ({VERSION}) \| [^|\n]+ \| \[MODEL v\1\] \|$',
        {
            n.version: f'| {n.version} | {n.summary} | [MODEL v{n.version}] |'
            for n in notes
        },
        'delivered milestones',
    )
    return text[: start + table.start()] + rows + text[start + table.end() :]


# !SECTION
