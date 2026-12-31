"""
:mod:`modellang_core.science.geology` module.

Geological time intervals and compilation of field observations.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import combinations, pairwise
from pathlib import Path
from typing import TYPE_CHECKING

from ..commands import run_report
from ..kernel import require
from ..language.records import typed_facts
from ..language.source import Node
from ..lexical import ID
from ..logic.horn import Program, Proof, close
from ..ontology import STD
from .si import _number, convert, display

if TYPE_CHECKING:
    from ..language.records import Module

# SECTION: CONSTANTS


STANDARD = STD / 'geology.model'
# ICS 2024/12. Each entry gives the older boundary and its quoted error in Ma.
BOUNDS = {
    'Eon': 'Phanerozoic:538.8:0.6 Proterozoic:2500 Archean:4031:3 Hadean:4567',
    'Era': 'Cenozoic:66 Mesozoic:251.902:0.024 Paleozoic:538.8:0.6 Neoproterozoic:1000 Mesoproterozoic:1600 Paleoproterozoic:2500 Neoarchean:2800 Mesoarchean:3200 Paleoarchean:3600 Eoarchean:4031:3',
    'Period': 'Quaternary:2.58 Neogene:23.04 Paleogene:66 Cretaceous:143.1:0.6 Jurassic:201.4:0.2 Triassic:251.902:0.024 Permian:298.9:0.15 Carboniferous:358.86:0.19 Devonian:419.62:1.36 Silurian:443.1:0.9 Ordovician:486.85:1.5 Cambrian:538.8:0.6',
}
ROCKS = {
    'IgneousRock': 'Granite Basalt Gabbro Rhyolite',
    'SedimentaryRock': 'Sandstone Limestone Shale Conglomerate',
    'MetamorphicRock': 'Marble Gneiss Quartzite Slate',
}
KINDS = {'Rock', *ROCKS, *(n for group in ROCKS.values() for n in group.split())}
UNITS: dict[str, Fraction | int] = {
    'a': Fraction(1, 10**6),
    'ka': Fraction(1, 1000),
    'Ma': 1,
    'Ga': 1000,
}


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the geology command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from ..language.validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model geology',
        description='Compare geological ages and inspect field observations.',
    )
    sub = parser.add_subparsers(dest='op', required=True)
    for op, desc in dict(
        time='AGE, e.g. 150 ± 2 Ma',
        compare='AGE with AGE',
        date='FRACTION remaining with half-life AGE',
        scale='list older boundaries in Ma',
        report='FILE',
    ).items():
        child = sub.add_parser(op, help=desc, description=desc)
        if op != 'scale':
            child.add_argument('values', nargs=1 if op == 'report' else '+')
    return run_report(
        parser,
        argv,
        lambda args: (
            evaluate(['report'], checked_file(Path(args.values[0])))
            if args.op == 'report'
            else evaluate([args.op, *getattr(args, 'values', [])])
        ),
    )


def compare(
    a: tuple[Fraction, Fraction],
    b: tuple[Fraction, Fraction],
) -> str:
    """
    Compare the ages of two possibly overlapping intervals.

    Parameters
    ----------
    a : tuple
        Lower and upper bounds of the first age.
    b : tuple
        Lower and upper bounds of the second age.

    Returns
    -------
    str
        Age ordering or an inconclusive verdict.
    """
    if a[0] > b[1]:
        return 'OLDER'
    if b[0] > a[1]:
        return 'YOUNGER'
    if a[0] == a[1] == b[0] == b[1]:
        return 'EQUAL'
    return 'UNKNOWN'


def date(
    fraction: str,
    half_life: str,
) -> str:
    """
    Estimate elapsed time from the remaining fraction and half-life.

    Parameters
    ----------
    fraction : Fraction
        Remaining proportion of the initial quantity.
    half_life : str
        Time required for the original amount to halve.

    Returns
    -------
    str
        Elapsed time range with applicable interval labels.
    """
    f = _number(fraction)
    require(0 < f <= 1, 'remaining fraction must be in (0, 1]')
    lo, hi = measurement(half_life)
    require(lo > 0, 'half-life must be positive')
    d = f.denominator
    if f.numerator == 1 and d & (d - 1) == 0:
        whole_cycles = d.bit_length() - 1
        return report((lo * whole_cycles, hi * whole_cycles))
    with localcontext() as ctx:
        ctx.prec = 36

        def decimal(
            q: Fraction,
        ) -> Decimal:
            """
            Convert a rational value to decimal for display.

            Parameters
            ----------
            q : Fraction
                Rational value to convert.

            Returns
            -------
            Decimal
                Decimal approximation at the active precision.
            """
            return Decimal(q.numerator) / q.denominator

        cycles = (Decimal(d).ln() - Decimal(f.numerator).ln()) / Decimal(2).ln()
        return f'≈ [{cycles * decimal(lo):.12g}, {cycles * decimal(hi):.12g}] Ma'


def evaluate(
    args: list[str],
    program: Program | None = None,
) -> str:
    """
    Evaluate a geological comparison or dating request.

    Parameters
    ----------
    args : sequence
        Operands in the order supplied by the caller.
    program : Program, optional
        Parsed ontology, facts, rules, and commands.

    Returns
    -------
    str
        Requested geological report.

    Raises
    ------
    ValueError
        If the operation or measurement syntax is unsupported.
    """

    def age(
        value: str,
    ) -> tuple[Fraction, Fraction]:
        """
        Look up a named age or parse an explicit range.

        Parameters
        ----------
        value : str
            Measurement text or a named observation.

        Returns
        -------
        tuple
            Measured bounds for the supplied age.
        """
        if program and re.fullmatch(ID, value):
            facts = program[1]
            facts = typed_facts(facts, 'load a geological ontology', 'geology_ages')
            key = facts.module.resolve(value, 'individual')
            require(key in facts.geology_ages, 'no age for ' + value)
            return facts.geology_ages[key]
        return measurement(value)

    if args == ['scale']:
        return '\n'.join(
            f'{rank} {name} to {display(end)} ± {display(err)} Ma'
            for rank, name, _, _, end, err in scale()
        )
    if args == ['report'] and program:
        return (
            '\n'.join(
                k + ' ' + v
                for k, v in getattr(program[1], 'geology_results', {}).items()
            )
            or 'No local measurements.'
        )
    if args[:1] == ['time']:
        return report(age(' '.join(args[1:])))
    if args[:1] == ['compare'] and 'with' in args:
        i = args.index('with')
        a, b = ' '.join(args[1:i]), ' '.join(args[i + 1 :])
        if program and all(re.fullmatch(ID, v) for v in (a, b)):
            _, facts, rules, _ = program
            facts = typed_facts(facts, 'load a geological ontology', 'geology_ages')
            x, y = (facts.module.resolve(v, 'individual') for v in (a, b))
            proof, _ = close(facts, rules)
            require(
                all(('isa', v, 'StdGeology.GeologicUnit') in proof for v in (x, y)),
                'expected two geologic units',
            )
            for u, v, result in [(x, y, 'OLDER'), (y, x, 'YOUNGER')]:
                if ('StdGeology.older_than', u, v) in proof:
                    return result
            if x == y:
                return 'EQUAL'
            if not {x, y} <= facts.geology_ages.keys():
                return 'UNKNOWN'
        return compare(age(a), age(b))
    if args[:1] == ['date'] and args[2:5] == ['remaining', 'with', 'half-life']:
        return date(args[1], ' '.join(args[5:]))
    raise ValueError('expected time, compare, date, scale or report')


def intervals(
    bounds: tuple[Fraction, Fraction],
) -> Iterator[tuple[str, str, bool]]:
    """
    Enumerate time intervals that overlap the measured bounds.

    Parameters
    ----------
    bounds : tuple
        Lower and upper limits of the measurement.

    Yields
    ------
    tuple
        Matching interval with its boundary classification.
    """
    lo, hi = bounds
    for rank, name, start, delta, end, error in scale():
        if hi >= start - delta and lo <= end + error:
            yield rank, name, (not start or lo > start + delta) and hi < end - error


def measurement(
    value: str,
    length: bool = False,
) -> tuple[Fraction, Fraction]:
    """
    Normalize a measurement to lower and upper limits.

    Parameters
    ----------
    value : str
        Measurement text or a named observation.
    length : bool, optional
        Whether the quantity represents a length.

    Returns
    -------
    tuple
        Normalized lower and upper bounds.

    Raises
    ------
    ValueError
        If the measurement does not include a value and unit.
    """
    m = re.fullmatch(r'(\S+?)(?:\s*(?:±|\+/-)\s*(\S+))?\s+(\S+)', value.strip())
    if not m:
        raise ValueError('expected VALUE [± ERROR] UNIT')
    center, width = _number(m[1]), _number(m[2] or '0')
    require(center >= width >= 0, 'negative measurement, error or lower endpoint')
    factor: Fraction | int
    if length:
        factor = convert(1, m[3], 'm')
    else:
        require(m[3] in UNITS, 'expected a, ka, Ma or Ga')
        factor = UNITS[m[3]]
    return (center - width) * factor, (center + width) * factor


def read_block(
    module: Module,
    block: Node,
) -> dict[str, str]:
    """
    Compile field observations and their measured ranges.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Root of the indented declarations to read.

    Returns
    -------
    dict
        Compiled observations by identifier.
    """
    prefix = module.import_prefix(STANDARD, block)
    facts = module.program[1]
    parts: dict[str, dict[str, tuple[str, Node]]] = {}
    for section, _, part in block.mapping():
        part.check(
            section in ('rocks', 'sections', 'ages', 'thicknesses'),
            'unknown geology subsection',
        )
        parts[section] = {}
        for name, value, row in part.mapping():
            row.check(
                re.fullmatch(ID, name) and value,
                'expected a name and declaration',
            )
            parts[section][name] = (value, row)
    rocks = parts.get('rocks', {})
    ages = {}
    results = {}

    def add(
        p: str,
        x: str,
        y: str,
        row: Node,
    ) -> None:
        """
        Record a field relationship with its source location.

        Parameters
        ----------
        p : str
            Predicate of the generated fact.
        x : str
            Subject of the generated fact.
        y : str
            Object of the generated fact.
        row : Node
            Source declaration that supports the generated facts.
        """
        facts.setdefault((p, x, y), f'geology line {row.line}')

    for name, (value, row) in rocks.items():
        kind, sep, minerals = value.partition(' containing ')
        row.check(kind in KINDS, 'unknown rock type ' + kind)
        add('isa', name, prefix + kind, row)
        if sep:
            for mineral in minerals.split(','):
                mineral = mineral.strip()
                row.check(re.fullmatch(ID, mineral), 'expected a mineral name')
                add(prefix + 'contains', name, prefix + mineral, row)
    for section in ('ages', 'thicknesses'):
        length = section == 'thicknesses'
        for name, (value, row) in parts.get(section, {}).items():
            row.check(name in rocks, 'undeclared rock ' + name)
            try:
                bounds = measurement(value, length)
            except ValueError as exc:
                row.fail(str(exc))
            results[name + ' ' + ('thickness' if length else 'age')] = report(
                bounds,
                length,
            )
            if length:
                ident = name + '_thickness'
                row.check(ident not in rocks, 'reserved thickness identifier')
                add('isa', ident, prefix + 'Thickness', row)
                add(prefix + 'has_thickness', name, ident, row)
            else:
                ages[name] = bounds
                for _, interval, certain in intervals(bounds):
                    if certain:
                        add(prefix + 'formed_during', name, prefix + interval, row)
    for a, b in combinations(ages, 2):
        result = compare(ages[a], ages[b])
        if result in ('OLDER', 'YOUNGER'):
            x, y = (a, b) if result == 'OLDER' else (b, a)
            add(prefix + 'older_than', x, y, parts['ages'][x][1])
    for _name, (value, row) in parts.get('sections', {}).items():
        m = re.fullmatch(r'(upright|overturned|unknown) \[([^\]]+)\]', value)
        if not m:
            row.fail('expected orientation [bottom, ..., top]')
        layers = [v.strip() for v in m[2].split(',')]
        row.check(
            len(layers) >= 2
            and len(set(layers)) == len(layers)
            and set(layers) <= rocks.keys(),
            'expected distinct declared layers',
        )
        for layer in layers:
            add('isa', layer, prefix + 'Stratum', row)
        for x, y in pairwise(layers):
            add(prefix + 'below', x, y, row)
            if m[1] != 'unknown':
                if m[1] == 'overturned':
                    x, y = y, x
                add(prefix + 'older_than', x, y, row)
    module.geology_ages = {module.namespace + '.' + k: v for k, v in ages.items()}
    return results


def report(
    bounds: tuple[Fraction, Fraction],
    length: bool = False,
) -> str:
    """
    Format a measurement range with applicable time labels.

    Parameters
    ----------
    bounds : tuple
        Lower and upper limits of the measurement.
    length : bool, optional
        Whether the quantity represents a length.

    Returns
    -------
    str
        Range in meters or millions of years.
    """
    lo, hi = bounds
    span = f'[{display(lo)}, {display(hi)}]'
    if length:
        return span + ' m'
    labels = [name if certain else name + '?' for _, name, certain in intervals(bounds)]
    if hi > 4567:
        labels.append('outside chart')
    return span + ' Ma — ' + ', '.join(labels)


def scale() -> Iterator[
    tuple[str, str, Fraction | int, Fraction | int, Fraction, Fraction | int]
]:
    """
    Enumerate the geological time scale with boundary uncertainties.

    Yields
    ------
    tuple
        Rank, interval name, and boundary measurements.
    """
    for rank, entries in BOUNDS.items():
        start: Fraction | int = 0
        delta: Fraction | int = 0
        for item in entries.split():
            name, boundary, *errors = item.split(':')
            end = Fraction(boundary)
            error = Fraction(errors[0]) if errors else 0
            yield rank, name, start, delta, end, error
            start, delta = end, error


def validate(
    ages: dict[str, tuple[Fraction, Fraction]],
    proof: Proof,
) -> None:
    """
    Check inferred age relationships against recorded measurements.

    Parameters
    ----------
    ages : dict
        Measured age bounds by object.
    proof : dict
        Derived atoms and their supporting evidence.
    """
    for p, x, y in proof:
        if p == 'StdGeology.older_than' and x in ages and y in ages:
            require(
                ages[x][1] > ages[y][0],
                f'CONTRADICTION — {x} cannot be older than {y} within their age bounds',
            )


# !SECTION
