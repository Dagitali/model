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
    from .check_roadmap import number, validate
    from .prepare_release import apply_changes
else:
    from check_roadmap import number, validate
    from prepare_release import apply_changes

# SECTION: CONSTANTS

NUMBER = r'(?:0|[1-9][0-9]*)'
STABLE = rf'{NUMBER}\.{NUMBER}\.{NUMBER}'
VERSION = rf'{STABLE}(?:-rc\.[1-9][0-9]*)?'

DAY = r'[0-9]{4}-[0-9]{2}-[0-9]{2}'

ARCHIVE = 'docs/releases/README.md'
CHANGELOG = 'CHANGELOG.md'
ROADMAP = 'ROADMAP.md'
README = 'README.md'

# !SECTION

# SECTION: CLASSES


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
        text = path.read_text(encoding='utf8')
        titles = re.findall(rf'^# MODEL v({VERSION})$', text, re.M)
        if len(titles) != 1 or titles[0] in dates or path.name != f'v{titles[0]}.md':
            raise ValueError(f'Duplicate or invalid release version in {path.name}')
        version = titles[0]
        intro = text.partition(f'# MODEL v{version}')[2].strip().split('\n\n', 1)[0]
        intro = ' '.join(intro.splitlines())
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


def replace_block(
    text: str,
    key: str,
    content: str,
) -> str:
    """
    Replace one delimited Markdown block without touching its surroundings.

    Parameters
    ----------
    text : str
        Markdown document.
    key : str
        Unique section identifier.
    content : str
        Generated Markdown.

    Returns
    -------
    str
        Updated document.

    Raises
    ------
    ValueError
        If markers are missing, repeated, reversed, or nested.
    """
    start = f'<!-- releases:{key} -->\n'
    end = f'<!-- /releases:{key} -->'
    prefix, _, rest = text.partition(start)
    old, sep, suffix = rest.partition(end)
    if text.count(start) != 1 or text.count(end) != 1 or not sep or 'releases:' in old:
        raise ValueError(f'Invalid release markers for {key}')
    return prefix + start + content + '\n' + end + suffix


def check_dates(
    pages: dict[str, str],
    dates: dict[str, str],
) -> None:
    """
    Check existing records and proposed changes against the dated notes.

    Parameters
    ----------
    pages : dict
        Public Markdown indexes.
    dates : dict
        Authored date for each release.

    Raises
    ------
    ValueError
        If an index repeats a version or disagrees with the note.
    """
    contents = pages[CHANGELOG].partition('\n## Unreleased')[0].splitlines()
    if contents.count('- [Unreleased](#unreleased)') != 1:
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
            if version in seen:
                raise ValueError(
                    f'Duplicate version {version} in {name} '
                    f'at lines {seen[version]} and {line}',
                )
            if dates.get(version) != day:
                raise ValueError(
                    f'Conflicting date or missing note for {version} in {name}',
                )
            seen[version] = line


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
    check_dates(pages, dates)
    newest = notes[-1]
    managed = '|'.join(re.escape(n.version) for n in notes)
    descending = list(reversed(notes))
    series: list[str] = []
    entries = []
    for note in descending:
        group = note.version.partition('-')[0].rsplit('.', 1)[0]
        if group not in series:
            if series:
                entries.append('')
            series.append(group)
            entries.append(f'## {group} Series\n')
        entries.append(
            fill(
                f'- [MODEL v{note.version}] — {note.day}.  {note.summary}  '
                f'See [changes for v{note.version}].',
                width=100,
                subsequent_indent='  ',
                break_long_words=False,
                break_on_hyphens=False,
            ),
        )
    blocks = {
        ARCHIVE: {
            'series': '\n'.join(
                f'- [{v} Series](#{v.replace('.', '')}-series)' for v in series
            ),
            'archive': '\n'.join(entries),
            'changes': '\n'.join(
                f'[changes for v{n.version}]: ../../CHANGELOG.md#{n.anchor}'
                for n in sorted(notes, key=lambda n: n.anchor)
            ),
        },
        CHANGELOG: {
            'contents': '\n'.join(
                f'- [\\[{n.version}\\] - {n.day}](#{n.anchor})' for n in descending
            ),
            'history': '\n\n'.join(
                f'## [{n.version}] - {n.day}\n\n'
                + fill(
                    f'[MODEL v{n.version}] — {n.summary}',
                    width=100,
                    break_long_words=False,
                    break_on_hyphens=False,
                )
                for n in descending
            ),
        },
        README: {
            'summary': fill(
                f'[MODEL v{current}] — {newest.day}.  {newest.summary}',
                width=100,
                break_long_words=False,
                break_on_hyphens=False,
            ),
            'badge': (
                '[release badge]: https://img.shields.io/badge/release-'
                f'{current.replace('-', '--')}-blue.svg'
            ),
        },
        ROADMAP: {},
    }
    for name, sections in blocks.items():
        prefix = '' if name == ARCHIVE else 'docs/releases/'
        sections['notes'] = '\n'.join(
            f'[MODEL v{n.version}]: {prefix}v{n.version}.md'
            for n in (
                [newest]
                if name == README
                else sorted(notes, key=lambda n: f'v{n.version}.md')
            )
        )
        for key, content in sections.items():
            if key in ('notes', 'changes', 'badge'):
                # Reference definitions must form a contiguous Markdown footer.
                label = {
                    'notes': rf'MODEL v(?:{managed})',
                    'changes': rf'changes for v(?:{managed})',
                    'badge': 'release badge',
                }[key]
                labels = re.findall(rf'^\[({label})\]:', pages[name], re.M)
                if len(labels) != len(set(labels)):
                    raise ValueError(f'Duplicate {key} reference in {name}')
                fields = rf'(?:^\[{label}\]: [^\n]+\n)+'
                pages[name], count = re.subn(
                    fields,
                    content + '\n',
                    pages[name],
                    flags=re.M,
                )
                if count != 1:
                    raise ValueError(f'Expected one {key} reference group in {name}')
            else:
                pages[name] = replace_block(pages[name], key, content)
    # Keep the delivered table continuous. Only generated rows immediately
    # above its end marker belong to the release index.
    marker = '<!-- releases:milestones -->'
    prefix, _, suffix = pages[ROADMAP].partition(marker)
    versions = re.findall(rf'^\| ({VERSION}) \|', prefix, re.M)
    if len(versions) != len(set(versions)):
        raise ValueError('Duplicate version in ROADMAP.md')
    if pages[ROADMAP].count(marker) != 1:
        raise ValueError('Expected one milestone marker in ROADMAP.md')
    rows = ''.join(
        f'| {n.version} | {n.summary} | [MODEL v{n.version}] |\n' for n in notes
    )
    prefix = re.sub(
        rf'(?:^\| ({VERSION}) \| [^|\n]+ \| \[MODEL v\1\] \|\n)+\Z',
        '',
        prefix,
        flags=re.M,
    )
    pages[ROADMAP] = prefix + rows + marker + suffix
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


# !SECTION
