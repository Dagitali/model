"""
:mod:`modellang_core.meteorology` module.

Compile grouped weather records and compare like measurements exactly.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING, Self

from .commands import run_report
from .kernel import require
from .logic import ID, Program
from .si import _number, convert, display
from .syntax import Node

if TYPE_CHECKING:
    from .modules import Module

# SECTION: CONSTANTS (1 of 2)


STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'meteorology.model'
# Class, canonical symbol and supported input units.
KINDS = {
    'pressure': ('StationPressure', 'Pa', ('Pa', 'hPa', 'kPa')),
    'sea_level_pressure': ('SeaLevelPressure', 'Pa', ('Pa', 'hPa', 'kPa')),
    'temperature': ('AirTemperature', 'K', ('K', '°C')),
    'humidity': ('RelativeHumidity', '%', ('%',)),
    'precipitation': ('PrecipitationDepth', 'm', ('mm', 'cm', 'm')),
    'wind_speed': ('WindSpeed', 'm/s', ('m/s', 'km/h')),
    'wind_direction': ('WindDirection', '°', ('°',)),
}
DURATIONS = {'s': 1, 'min': 60, 'h': 3600}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Reading:
    """
    Retain a weather observation and its normalized measurement.

    Attributes
    ----------
    station : str
        Station that reported the observation.
    instant : str
        Normalized observation timestamp.
    source : str
        Provenance of the weather record.
    original : str
        Measurement as reported by the source.
    kind : str
        Type of weather measurement.
    value : Fraction
        Exact measurement after conversion.
    duration : Fraction or None
        Observation period, when the measurement spans an interval.
    """

    station: str
    instant: str
    source: str
    original: str
    kind: str
    value: Fraction
    duration: Fraction | None

    def describe(self: Self) -> str:
        """
        Display the original measurement alongside its conversion.

        Returns
        -------
        str
            Original reading and canonical measurement.
        """
        return (
            f'{self.original} = {display(self.value)} {KINDS[self.kind][1]} '
            f'at {self.station} on {self.instant} from {self.source}'
        )


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def timestamp(
    value: str,
) -> str:
    """
    Normalize a timestamp with an explicit offset to UTC.

    Parameters
    ----------
    value : str
        Observation timestamp with a time zone offset.

    Returns
    -------
    str
        UTC timestamp in ISO notation.

    Raises
    ------
    ValueError
        If the timestamp or UTC offset is invalid.
    """
    require(
        re.fullmatch(
            r'\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)',
            value,
        ),
        'expected date and time with Z or an explicit UTC offset',
    )
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(UTC).isoformat().replace('+00:00', 'Z')
    except (ValueError, OverflowError) as exc:
        raise ValueError('invalid observation time') from exc


def parse_reading(
    text: str,
    station: str,
    instant: str,
    source: str,
) -> Reading:
    """
    Parse a measurement with its station, time and provenance.

    Parameters
    ----------
    text : str
        Source text to interpret.
    station : str
        Name of the observing station.
    instant : str
        Timestamp of the observation.
    source : str
        Provenance label for this observation.

    Returns
    -------
    Reading
        Original observation and normalized value.
    """
    parts = text.split()
    require(len(parts) in (3, 6), 'expected QUANTITY VALUE UNIT [over NUMBER UNIT]')
    kind, number, unit = parts[:3]
    require(kind in KINDS, 'unknown weather quantity ' + kind)
    _, target, units = KINDS[kind]
    require(unit in units, f'expected {' or '.join(units)} for {kind}')
    value = _number(number)
    if unit == 'km/h':
        value *= Fraction(5, 18)
    elif unit != target:
        value = convert(value, unit, target)
    require(value >= 0, 'negative canonical value for ' + kind)
    if kind.endswith('pressure'):
        require(value > 0, 'pressure must be positive')
    if kind == 'humidity':
        require(value <= 100, 'expected relative humidity from 0 to 100 %')
    if kind == 'wind_direction':
        require(value <= 360, 'expected direction from 0 to 360 °')
        value %= 360
    duration = None
    if len(parts) == 6:
        require(
            parts[3] == 'over' and parts[5] in DURATIONS,
            'expected over NUMBER s, min or h',
        )
        duration = _number(parts[4]) * DURATIONS[parts[5]]
        require(duration > 0, 'observation period must be positive')
    require(
        kind != 'precipitation' or duration is not None,
        'precipitation requires an accumulation period',
    )
    return Reading(station, instant, source, text, kind, value, duration)


# !SECTION


# SECTION: CONSTANTS (2 of 2)


CONTEXT = ('kind', 'station', 'instant', 'duration')


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def compare(
    a: Reading,
    b: Reading,
) -> str:
    """
    Compare observations after checking that their contexts match.

    Parameters
    ----------
    a : Reading
        First recorded observation.
    b : Reading
        Second recorded observation.

    Returns
    -------
    str
        Comparison outcome or reason for incomparability.
    """
    differences = [field for field in CONTEXT if getattr(a, field) != getattr(b, field)]
    if differences:
        return 'INCOMPARABLE — ' + ', '.join(differences)
    return 'MATCH' if a.value == b.value else 'DIFFERENT'


def read_block(
    module: Module,
    block: Node,
) -> dict[str, Reading]:
    """
    Compile weather records and their normalized quantities.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Root of the indented declarations to read.

    Returns
    -------
    dict
        Observations indexed by declaration name.
    """
    alias = next(
        (key for key, dep in module.imports.items() if dep.path == STANDARD),
        None,
    )
    block.check(alias, 'meteorology requires a direct import of std.meteorology')
    prefix = alias + '.'
    facts = module.program[1]
    records = {}
    roles = {}

    def declare(
        name: str,
        kind: str,
        row: Node,
    ) -> None:
        """
        Declare a weather symbol at its source row.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        kind : str
            Category of declaration or operation.
        row : object
            Current record in the input sequence.
        """
        row.check(re.fullmatch(ID, name), 'expected an identifier')
        row.check(
            name not in roles
            or (kind in ('Station', 'Source', 'Instant') and roles[name] == kind),
            'conflicting name ' + name,
        )
        roles[name] = kind
        facts.setdefault(('isa', name, prefix + kind), f'meteorology line {row.line}')

    for group, _, part in block.mapping():
        fields = {k: (v, n) for k, v, n in part.mapping()}
        part.check(
            set(fields) == {'at', 'time', 'from', 'readings'},
            'expected at, time, from and readings',
        )
        station, when, source = (fields[k][0] for k in ('at', 'time', 'from'))
        try:
            instant = timestamp(when)
        except ValueError as exc:
            fields['time'][1].check(False, str(exc))
        instant_id = 'UTC_' + re.sub(r'\D', '', instant)
        declare(group, 'Report', part)
        declare(station, 'Station', fields['at'][1])
        declare(source, 'Source', fields['from'][1])
        declare(instant_id, 'Instant', fields['time'][1])
        for relation, obj in (
            ('station', station),
            ('time', instant_id),
            ('source', source),
        ):
            facts[prefix + relation, group, obj] = f'meteorology line {part.line}'
        for name, text, row in fields['readings'][1].mapping():
            try:
                reading = parse_reading(text, station, instant, source)
            except ValueError as exc:
                row.check(False, str(exc))
            declare(name, KINDS[reading.kind][0], row)
            records[name] = reading
            facts[prefix + 'reported_in', name, group] = f'meteorology line {row.line}'
    groups = {}
    for name, reading in records.items():
        context = tuple(getattr(reading, field) for field in CONTEXT)
        groups.setdefault(context, []).append(name)
    for names in groups.values():
        for x, y in combinations(names, 2):
            result = compare(records[x], records[y])
            relation = 'agrees_with' if result == 'MATCH' else 'differs_from'
            facts[prefix + relation, x, y] = f'meteorology comparison of {x} and {y}'
    return records


def evaluate(
    args: list[str],
    program: Program,
) -> str:
    """
    Format the requested observations or comparison.

    Parameters
    ----------
    args : sequence
        Operands in the order supplied by the caller.
    program : Program
        Parsed ontology, facts, rules and commands.

    Returns
    -------
    str
        Weather report or comparison text.
    """
    records = getattr(program[1], 'weather', {})
    require(records, 'load a file with a meteorology block')
    if args == ['report']:
        names = list(records)
    else:
        require(
            len(args) == 4 and args[0] == 'compare' and args[2] == 'with',
            'expected report or compare NAME with NAME',
        )
        names = [args[1], args[3]]
        for name in names:
            require(name in records, 'unknown reading ' + name)
        require(names[0] != names[1], 'expected distinct readings')
    lines = [name + ' — ' + records[name].describe() for name in names]
    if args[0] == 'compare':
        lines.insert(0, compare(*(records[n] for n in names)))
    return '\n'.join(lines)


def command(
    argv: list[str],
) -> int:
    """
    Run the meteorology command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from .validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model meteorology',
        description='Inspect weather records and reconcile observations.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in (
        ('report', 'show original and normalized readings'),
        ('compare', 'compare two readings in a file'),
    ):
        p = sub.add_parser(op, help=desc, description=desc)
        p.add_argument('file', type=Path)
        if op == 'compare':
            p.add_argument('first')
            p.add_argument('link', choices=['with'], metavar='with')
            p.add_argument('second')
    return run_report(
        parser,
        argv,
        lambda args: evaluate(
            ['report']
            if args.op == 'report'
            else ['compare', args.first, 'with', args.second],
            checked_file(args.file),
        ),
    )


# !SECTION
