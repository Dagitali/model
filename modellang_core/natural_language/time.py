"""
:mod:`modellang_core.natural_language.time` module.

Translate controlled English about dated roles.

Notes
-----
Encoding fixes the dates of relative time expressions.
"""

import re
from bisect import bisect_left
from collections import defaultdict
from datetime import date
from functools import partial
from pathlib import Path

from ..language.source import bullets
from ..language.syntax import CURRENT_HEADERS, dump_ir, parse, typed_facts
from ..lexical import ID
from ..logic.temporal import END, day, iso

# SECTION: CONSTANTS


DATE = r'[0-9]{4}(?:-[0-9]{2}-[0-9]{2})?'
ART = r'(?:(?:a|an) )?'


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _merge_period(
    periods: list[tuple[int, int]],
    bounds: tuple[int, int],
) -> tuple[int, int]:
    """
    Insert a period and coalesce touching or overlapping neighbors.

    Parameters
    ----------
    periods : list of tuple
        Sorted, disjoint periods for one individual and role, updated in place.
    bounds : tuple
        Inclusive start and exclusive end of the new period.

    Returns
    -------
    tuple
        Connected period containing the new observation.
    """
    start, end = bounds
    left = bisect_left(periods, bounds)
    if left and periods[left - 1][1] >= start:
        left -= 1
    right = left
    while right < len(periods) and periods[right][0] <= end:
        a, b = periods[right]
        start, end = min(start, a), max(end, b)
        right += 1
    periods[left:right] = [(start, end)]
    return start, end


# !SECTION


# SECTION: FUNCTIONS


def boundary(
    s: str,
) -> int:
    """
    Resolve a calendar year or date to its starting day.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    int
        Ordinal day of the boundary.
    """
    return day(s + '-01-01' if len(s) == 4 else s)


def compile_time(
    text: str,
    name: str = 'Example',
    today: str | None = None,
) -> dict[str, object]:
    """
    Compile a controlled timeline into MODEL.

    Parameters
    ----------
    text : str
        Controlled-language sentences to compile.
    name : str, optional
        Identifier for the generated ontology.
    today : str, optional
        ISO reference date for relative expressions.

    Returns
    -------
    dict[str, object]
        Generated ontology and source records.

    Raises
    ------
    ValueError
        If the input or requested ontology name is invalid.
    """
    if not re.fullmatch(ID, name):
        raise ValueError('invalid ontology name')
    now = day(today or date.today().isoformat())
    if not text.strip().endswith('.'):
        raise ValueError('expected a period')
    roles: defaultdict[str, dict[str, list[tuple[int, int]]]] = defaultdict(dict)
    order = set()
    records = []
    for i, raw in enumerate(text.strip()[:-1].split('.'), 1):
        s = ' '.join(raw.split())
        m = re.fullmatch(rf'({ID}) (.+)', s)
        if not m:
            raise ValueError(f'sentence {i}: expected a named individual')
        who, phrase = m.groups()
        ref = None
        if who.lower() in ('he', 'she', 'it', 'they'):
            if len(roles) != 1 or who.lower() == 'they':
                raise ValueError(f'sentence {i}: clarification required for {who}')
            ref = who = next(iter(roles))
        if who.lower() in (
            'someone',
            'everyone',
            'nobody',
            'something',
            'every',
            'some',
            'no',
        ):
            raise ValueError('expected a named individual')

        match = partial(re.fullmatch, string=phrase, flags=re.I | re.ASCII)

        def cls(
            token: str,
        ) -> str:
            """
            Capitalize a temporal class name.

            Parameters
            ----------
            token : str
                Source token to interpret.

            Returns
            -------
            str
                Capitalized class identifier.
            """
            return token[0].upper() + token[1:]

        bounds = None
        if t := match(rf'was {ART}({ID}) before becoming {ART}({ID})'):
            first, second = map(cls, t.groups())
            roles[who].setdefault(first, [])
            roles[who].setdefault(second, [])
            order.add(f'{who}.{first} before {who}.{second}')
        else:
            if t := match(rf'was {ART}({ID}) in ([0-9]{{4}})'):
                a = boundary(t[2])
                bounds = (
                    a,
                    END if t[2] == '9999' else date(int(t[2]) + 1, 1, 1).toordinal(),
                )
            elif t := match(rf'became {ART}({ID}) (?:in|on) ({DATE})'):
                bounds = (boundary(t[2]), END)
            elif t := match(rf'is currently {ART}({ID})'):
                bounds = (now, now + 1)
            elif t := match(rf'was {ART}({ID}) on ({DATE})'):
                a = day(t[2])
                bounds = (a, a + 1)
            elif t := match(rf'was {ART}({ID}) from ({DATE}) until ({DATE}|present)'):
                bounds = (
                    boundary(t[2]),
                    END if t[3].lower() == 'present' else boundary(t[3]),
                )
            else:
                raise ValueError(f'sentence {i}: unsupported temporal statement')
            key = cls(t[1])
            if bounds[0] >= bounds[1]:
                raise ValueError('empty or reversed interval')
            bounds = _merge_period(roles[who].setdefault(key, []), bounds)
        records.append(
            dict(
                sentence=i,
                text=raw.strip() + '.',
                status='contextual'
                if ref or 'currently' in phrase.lower()
                else 'explicit',
                referent=ref,
                bounds=[iso(v) for v in bounds] if bounds else None,
            ),
        )
    lines = [f'ontology: {name}', 'version: 1', '', 'timeline:']
    for who, items in sorted(roles.items()):
        lines.append(f'  {who}:')
        for role, periods in sorted(items.items()):
            lines.append(f'    {role}:')
            if not periods:
                lines.append('      undated')
                continue
            if len(periods) > 1:
                raise ValueError(
                    'only one contiguous period per individual and role is supported',
                )
            (span,) = periods
            if span[1] == span[0] + 1:
                lines.append('      at: ' + iso(span[0]))
            else:
                lines.extend(
                    ['      from: ' + iso(span[0]), '      until: ' + iso(span[1])],
                )
    if order:
        lines.extend(['ordering:', *('  - ' + edge for edge in sorted(order))])
    source = '\n'.join(lines)
    parse(source)
    return dict(model=source, records=records, reference_day=iso(now))


def decode_time(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Recover controlled English for a timeline.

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
    module = typed_facts(program[1], 'expected a temporal ontology').module
    if (
        module.version not in CURRENT_HEADERS and module.minor != 19
    ) or not module.events:
        raise ValueError('expected a timeline')
    lines = []
    for key, span in module.events.items():
        if not span:
            continue
        who, role = key.split('.')
        a, b = span
        tail = f'on {iso(a)}' if b == a + 1 else f'from {iso(a)} until {iso(b)}'
        lines.append(f'{who} was a {role} {tail}.')
    if 'ordering' in module.graph_blocks:
        for row in bullets(module.graph_blocks['ordering']):
            x, _, y = row.split()
            who, first = x.split('.')
            other, second = y.split('.')
            if who != other:
                raise ValueError('English ordering needs one subject')
            lines.append(f'{who} was a {first} before becoming a {second}.')
    result = '\n'.join(lines)
    model = compile_time(result, program[0])['model'] if result else None
    if not isinstance(model, str) or dump_ir(parse(model)) != dump_ir(program):
        raise ValueError('temporal English cannot preserve this program')
    return result


# !SECTION
