"""
:mod:`tests.integration.science.test_i_geology` module.

Test geological observations and time intervals.

Notes
-----
Cover uncertain boundaries, unit conversions, and relative ages.
"""

from collections.abc import Callable, Iterator
from fractions import Fraction
from typing import Self

import pytest

from modellang_core.language.validation import checked
from modellang_core.logic.horn import Program, close
from modellang_core.science import geology
from modellang_core.science.geology import KINDS, STANDARD
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import InvalidDeclarationSuite
from tests.support.repl import run_script

# SECTION: TYPE ALIASES


type Point = Fraction | int
type Bounds = tuple[Point, Point]


# !SECTION


# SECTION: CONSTANTS


measurement: Callable[[str], Bounds] = geology.measurement
compare: Callable[[Bounds, Bounds], str] = geology.compare
report: Callable[[Bounds], str] = geology.report
date: Callable[[str, str], str] = geology.date
evaluate: Callable[[list[str], Program | None], str] = geology.evaluate
scale: Callable[[], Iterator[tuple[str, str, Point, Point, Point, Point]]] = (
    geology.scale
)
FILE = EXAMPLES / 'sciences/geology.model'
SMALL = """ontology: Site
version: 1
imports:
  g: std.geology
geology:
  rocks:
    A: Sandstone
    B: Shale
    C: Limestone
  sections:
    Cliff: unknown [A, B, C]
"""


# !SECTION


# SECTION: TESTS


class TestGeology:
    """Exercise geological observations and time intervals."""

    def test_age_proofs(self: Self) -> None:
        """Prove relative ages."""
        program = checked(SMALL + '  ages:\n    A: 143 ± 2 Ma\n    C: 100 Ma\n', FILE)
        proof = close(*program[1:3])[0]
        assert ('StdGeology.older_than', 'Site.A', 'Site.C') in proof
        assert ('StdGeology.formed_during', 'Site.A', 'StdGeology.Mesozoic') in proof
        assert (
            'StdGeology.formed_during',
            'Site.A',
            'StdGeology.Jurassic',
        ) not in proof

    def test_boundary_uncertainty(self: Self) -> None:
        """Preserve uncertainty near time boundaries."""
        for value in ['143.1 Ma', '143.6 Ma', '145 ± 2 Ma']:
            line = report(measurement(value))
            assert 'Cretaceous?' in line
            assert 'Jurassic?' in line
            assert 'Mesozoic,' in line
        assert 'outside chart' in report(measurement('5 Ga'))
        assert 'Quaternary' in report(measurement('0 Ma'))

    def test_cli(self: Self) -> None:
        """Run geology commands."""
        assert '[2.45, 2.55] m' in cli_output('geology', 'report', FILE)
        assert cli_output('geology', 'compare', '1 Ga', 'with', '300 Ma') == 'OLDER\n'
        cli_error('geology', 'time', '9 m')

    def test_comparisons(self: Self) -> None:
        """Compare age intervals."""
        for other, answer in [
            ('11 Ma', 'UNKNOWN'),
            ('10 ± 1 Ma', 'UNKNOWN'),
            ('12 Ma', 'YOUNGER'),
            ('8 Ma', 'OLDER'),
        ]:
            assert compare(measurement('10 ± 1 Ma'), measurement(other)) == answer
        assert compare((1, 1), (1, 1)) == 'EQUAL'

    def test_conflicts(self: Self) -> None:
        """Detect conflicting age constraints."""
        for ages in ['    A: 100 Ma\n    C: 110 Ma', '    A: 100 Ma\n    C: 100 Ma']:
            with pytest.raises(ValueError):
                checked(
                    SMALL.replace('unknown', 'upright') + '  ages:\n' + ages + '\n',
                    FILE,
                )

    def test_crosscut(self: Self) -> None:
        """Infer crosscutting relationships."""
        program = checked(SMALL + 'facts:\n  - C g.cuts A\n', FILE)
        assert evaluate('compare A with C'.split(), program) == 'OLDER'
        assert evaluate('compare A with A'.split(), program) == 'EQUAL'
        with pytest.raises(ValueError, match='expected time'):
            evaluate(['compare', 'A'], program)

    def test_dates(self: Self) -> None:
        """Calculate radiometric dates."""
        assert '[98, 102]' in date('1/4', '50 ± 1 Ma')
        assert '[0, 0]' in date('1', '50 Ma')
        assert '1.58496' in date('1/3', '1 Ma')
        for f, age in [('0', '5 Ma'), ('1.1', '5 Ma'), ('1/2', '0 Ma')]:
            with pytest.raises(ValueError):
                date(f, age)

    def test_invalid(self: Self) -> None:
        """Reject invalid measurements."""
        for value in ['3 kg', '-1 Ma', '2 ± 3 Ma', '1 ± -1 Ma', '1/0 Ma', 'NaN Ma']:
            with pytest.raises(ValueError):
                measurement(value)
        with pytest.raises(ValueError):
            length: Callable[[str, bool], Bounds] = geology.measurement
            length('5 s', True)

    def test_repl(self: Self) -> None:
        """Inspect ages interactively."""
        out = run_script('geology', FILE)
        assert 'UNKNOWN\nOLDER' in out
        assert 'Therefore Base contains the element Silicon.' in out

    def test_scale(self: Self) -> None:
        """Read the geological time scale."""
        src = STANDARD.read_text(encoding='utf-8')
        rendered = evaluate(['scale'], None)
        for rank, name, *_ in scale():
            assert f'{rank} {name} to ' in rendered
            assert f'- {name} is_a {rank}\n' in src
        for name in KINDS:
            assert f'  - {name}\n' in src

    def test_sections(self: Self) -> None:
        """Check field section declarations."""
        for orientation, expected in [
            ('upright', 'OLDER'),
            ('overturned', 'YOUNGER'),
            ('unknown', 'UNKNOWN'),
        ]:
            program = checked(SMALL.replace('unknown', orientation), FILE)
            assert evaluate('compare A with C'.split(), program) == expected
            assert ('StdGeology.below', 'Site.A', 'Site.C') in close(*program[1:3])[0]

    def test_units(self: Self) -> None:
        """Convert geological measurements."""
        for age in ['1000000 a', '1000 ka', '0.001 Ga', '1 Ma']:
            assert measurement(age) == (1, 1)
        assert measurement('1000 +/- 100 ka') == measurement('1±0.1 Ma')


@InvalidDeclarationSuite.cases(
    [
        ('std.geology', 'std.si', 'direct import of std.geology'),
        ('unknown', 'horizontal', 'expected orientation'),
        ('B, C', 'B, A', 'distinct declared layers'),
        ('A, B', 'Z, B', 'distinct declared layers'),
        (
            'Shale',
            'Shale containing Banana',
            'expected individual, found undeclared name',
        ),
        ('Shale', 'Water', 'unknown rock type Water'),
    ],
)
class TestInvalidFieldObservations(InvalidDeclarationSuite):
    """Reject invalid field observations."""

    example = SMALL, FILE


# !SECTION
