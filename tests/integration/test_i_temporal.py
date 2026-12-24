"""
:mod:`tests.integration.test_i_temporal` module.

Test temporal reasoning and spatial closure.

Notes
-----
Check interval boundaries, provenance and conflicting observations.
"""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Database, compile_time, decode_time, parse
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_output, invoke
from tests.support.headers import compatibility_header
from tests.support.subtests import SubtestSuite

# SECTION: CONSTANTS


ROOT = EXAMPLES / 'temporal'
EDUCATION = (ROOT / 'education.model').read_text()
GEOMETRY = (ROOT / 'geometry.model').read_text()
SPATIAL = (ROOT / 'spatial.model').read_text()
STUDENTS = 'SELECT ?x FROM Education WHERE ?x is_a Student'
ALICE = [['Education.Alice']]
ORDERED = 'Alice was a student before becoming a teacher.'


# !SECTION


# SECTION: TESTS


class TestTemporal:
    """Exercise temporal reasoning and spatial closure."""

    @pytest.fixture(autouse=True)
    def open_database(self: Self) -> Iterator[None]:
        """
        Prepare an isolated in-memory store for each database test.

        Yields
        ------
        None
            Keep the connection open until the test finishes.
        """
        with Database(':memory:') as self.db:
            yield

    def test_dates(self: Self) -> None:
        """Parse calendar boundaries."""
        self.db.load(EDUCATION)
        for day, match in [
            ('2018-08-31', False),
            ('2018-09-01', True),
            ('2022-05-31', True),
            ('2022-06-01', False),
        ]:
            assert self.db.query(STUDENTS + ' AT ' + day)['rows'] == (
                ALICE if match else []
            )
        assert self.db.query(STUDENTS)['rows'] == []

    def test_invalid(self: Self) -> None:
        """Reject invalid interval input."""
        for v in ('2020-02-30', '2020-1-1', '2022-06-01', '2024-01-01'):
            with pytest.raises(ValueError):
                self.db.load(EDUCATION.replace('2018-09-01', v))
        assert self.db.history() == []

    def test_join(self: Self) -> None:
        """Join dated facts within their common interval."""
        self.db.load(EDUCATION)
        window = ' DURING 2018-01-01 TO 2026-01-01'
        assert self.db.query(STUDENTS + ' AND ?x is_a Teacher' + window)['rows'] == []
        assert self.db.query(STUDENTS + ' AND ?x is_a Person' + window)['rows'] == ALICE
        assert (
            self.db.query(STUDENTS.replace('Student', 'Teacher') + window)['rows']
            == ALICE
        )
        with pytest.raises(ValueError):
            self.db.query(STUDENTS + ' DURING 2020-03-01 TO 2020-01-01')

    def test_count(self: Self) -> None:
        """Count facts at the requested time."""
        self.db.load(EDUCATION)
        q = 'SELECT COUNT(*) FROM Education WHERE ?x is_a Person DURING 2010-01-01 TO 2030-01-01'
        assert self.db.query(q)['rows'] == [[1]]
        assert self.db.query(q, plan=True)['snapshot_count'] == 4

    def test_bitemporal(self: Self) -> None:
        """Distinguish observation time from revision time."""
        first = self.db.load(EDUCATION)
        self.db.load(EDUCATION.replace('2018-09-01', '2021-09-01'))
        q = STUDENTS + ' AT 2020-01-01'
        assert self.db.query(q)['rows'] == []
        assert self.db.query(q.replace(' WHERE', ' AS OF 1 WHERE'))['rows'] == ALICE
        assert (
            self.db.query(q, at=checked_field(first, 'created', str))['rows'] == ALICE
        )
        self.db.revert('Education', 1)
        assert self.db.query(q)['rows'] == ALICE

    def test_provenance(self: Self) -> None:
        """Preserve the source of dated facts."""
        self.db.load(EDUCATION.replace('instances:\n  Alice: Person\n', ''))
        steps = self.db.why('Education', 'Alice is_a Person AT 2020-05-17')
        assert 'timeline' in checked_field(steps[0], 'reason', str)
        assert 'Student,Person' in checked_field(steps[1], 'reason', str)
        assert steps[0]['valid_until'] == '2022-06-01'
        with pytest.raises(ValueError):
            self.db.why('Education', 'Alice is_a Teacher AT 2020-05-17')

    def test_interval_overlap_conflict(self: Self) -> None:
        """Detect conflicting overlapping intervals."""
        src = EDUCATION.replace(
            '  Student:\n    is: Person',
            '  Student:\n    is: Person\n    disjoint_with: Teacher',
        )
        self.db.load(src)
        with pytest.raises(ValueError, match='CONTRADICTION'):
            self.db.load(src.replace('2024-09-01', '2021-09-01'))
        assert len(self.db.history()) == 1

    def test_spatial_closure(self: Self) -> None:
        """Compute spatial closure."""
        self.db.load(SPATIAL.replace('prove:', '  - Plaza adjacent_to Hall\nprove:'))
        assert self.db.query('SELECT ?x FROM Atlas WHERE Building adjacent_to ?x')[
            'rows'
        ] == [['Atlas.Plaza']]
        assert self.db.query('SELECT ?x FROM Atlas WHERE Room inside ?x')['rows'] == [
            ['Atlas.Building'],
            ['Atlas.Campus'],
        ]

    def test_spatial_errors(self: Self) -> None:
        """Detect incompatible spatial facts."""
        for bad in ('Campus inside Room', 'Room intersects Plaza', 'Plaza above Hall'):
            with pytest.raises(ValueError, match='spatial'):
                self.db.load(SPATIAL.replace('prove:', f'  - {bad}\nprove:'))

    def test_recursive_time(self: Self) -> None:
        """Handle recursive temporal rules."""
        s = SPATIAL + 'timeline:\n  Room:\n    Open:\n      at: 2024-02-29\n'
        self.db.load(s)
        q = 'SELECT ?x FROM Atlas WHERE Room inside+ ?x AND Room is_a Open DURING 2024-01-01 TO 2025-01-01 ORDER BY ?x DESC LIMIT 1'
        assert self.db.query(q)['rows'] == [['Atlas.Campus']]

    @pytest.mark.parametrize('operation', [Database.backup, Database.migrate])
    def test_history_copy(
        self: Self,
        operation: Callable[[Database, Path], object],
        tmp_path: Path,
    ) -> None:
        """
        Preserve dated history through backup and migration.

        Parameters
        ----------
        operation : Callable
            Database operation used to copy the store.
        tmp_path : Path
            Isolated destination for the new database.
        """
        self.db.load(EDUCATION)
        destination = tmp_path / 'history.modeldb'
        operation(self.db, destination)
        with Database(destination) as other:
            assert other.query(STUDENTS + ' AT 2020-01-01')['rows'] == ALICE


class TestTemporalExamples(SubtestSuite):
    """Check temporal commands, context isolation and language round trips."""

    def test_examples(self: Self) -> None:
        """Run the temporal examples."""
        for name, n in (
            ('geometry', 2),
            ('education', 2),
            ('spatial', 6),
            ('intervals', 7),
        ):
            out = cli_output('prove', ROOT / f'{name}.model')
            assert out.count('PROVED goal') == n

    def test_context_assumptions(self: Self) -> None:
        """Limit assumptions to their context."""
        out = cli_output('prove', '-', source=GEOMETRY)
        first, second = out.split('PROVED goal Spherical')
        assert 'Euclidean [ParallelPostulate]' in first
        assert 'PositiveCurvature' not in first
        assert 'Spherical [PositiveCurvature]' in second
        assert 'ParallelPostulate' not in second

    def test_sibling_isolation(self: Self) -> None:
        """Isolate sibling contexts."""
        s = GEOMETRY.replace(
            '  Euclidean:\n    - TriangleAngleSum = 180',
            '  Euclidean:\n    - PositiveCurvature',
        )
        code, out, _ = invoke('prove', '-', source=s)
        assert code == 1
        assert 'REFUTED goal Euclidean / PositiveCurvature' in out
        s = s.replace(
            '    - PositiveCurvature\nprove:',
            '    - PositiveCurvature\n      - Globe\nprove:',
        ).replace('    - PositiveCurvature\n  Spherical:', '    - Globe\n  Spherical:')
        code, out, _ = invoke('prove', '-', source=s)
        assert code == 1
        assert 'UNKNOWN goal Euclidean / Globe' in out

    def test_refuted(self: Self) -> None:
        """Refute an invalid temporal claim."""
        code, out, _ = invoke(
            'prove',
            '-',
            source=GEOMETRY.replace(
                '    - TriangleAngleSum = 180',
                '    - TriangleAngleSum > 180',
            ),
        )
        assert code == 1
        assert 'REFUTED goal Euclidean' in out

    def test_context_errors(self: Self) -> None:
        """Reject invalid context declarations."""
        for original, replacement, message in (
            ('extends: Geometry', 'extends: Missing', 'unknown parent context'),
            ('extends: Geometry', 'extends: Euclidean', 'cyclic context'),
            (
                'ParallelPostulate\n  Spherical:',
                'ParallelPostulate\n      - ¬MetricSpace\n  Spherical:',
                'inconsistent or inconclusive assumptions',
            ),
            ('prove:', '      - PositiveCurvature = 1\nprove:', 'incompatible type'),
            (
                'prove:',
                '      - PositiveCurvature + 1\nprove:',
                'invalid contextual expression',
            ),
        ):
            with (
                self.subtests.test(reason=message),
                pytest.raises(ValueError, match=message),
            ):
                parse(GEOMETRY.replace(original, replacement))

    def test_roundtrip(self: Self) -> None:
        """Round-trip dated roles through controlled English."""
        for text in (
            'Alice was a student in 2020.',
            'Alice became a teacher in 2024.',
            ORDERED,
            'Alice is currently a teacher.',
            'Alice was a teacher from 2020 until 2025.',
        ):
            s = checked_field(compile_time(text, today='2026-12-21'), 'model', str)
            assert compile_time(decode_time(s))['model'] == s
            if 'currently' in text:
                assert '2026-12-21' in s

    def test_ordering(self: Self) -> None:
        """Check interval ordering constraints."""
        s = checked_field(compile_time(ORDERED), 'model', str)
        assert 'from:' not in s
        goal = 'Alice.Student before Alice.Teacher'
        query = f'\ntemporal:\n  - {goal}'
        assert f'PROVED goal {goal}' in cli_output('prove', '-', source=s + query)
        undated = s.partition('ordering:')[0]
        code, output, error = invoke('prove', '-', source=undated + query)
        assert (code, error) == (1, '')
        assert f'UNKNOWN goal {goal}' in output
        with pytest.raises(
            ValueError,
            match='inconsistent or inconclusive temporal order',
        ):
            parse(s + '\n  - Alice.Teacher before Alice.Student')

    def test_invalid_intervals(self: Self) -> None:
        """Distinguish bad orderings, invalid goals and missing events."""
        source = checked_field(compile_time(ORDERED), 'model', str)
        for text, message in (
            (source.replace('before', 'after'), 'ordering expects'),
            (
                source + '\ntemporal:\n  - Alice.Student follows Alice.Teacher',
                'invalid temporal goal',
            ),
            (
                source + '\ntemporal:\n  - Alice.Student before Missing',
                'unknown interval',
            ),
        ):
            with (
                self.subtests.test(reason=message),
                pytest.raises(ValueError, match=message),
            ):
                parse(text)

    def test_cli(self: Self) -> None:
        """Run temporal commands."""
        out = cli_output('understand', ROOT / 'alice.txt', '--name', 'AliceHistory')
        assert out == (ROOT / 'alice.model').read_text()
        cli_output('roundtrip', '-', source=out)
        with pytest.raises(ValueError):
            compile_time(
                'Alice was a teacher in 2020. Bob was a teacher in 2020. He was a teacher in 2021.',
            )

    def test_undated_chain(self: Self) -> None:
        """Handle a chain of undated facts."""
        story = f'{ORDERED} Alice was a teacher before becoming a principal.'
        s = checked_field(compile_time(story), 'model', str)
        out = cli_output(
            'prove',
            '-',
            source=s + '\ntemporal:\n  - Alice.Student before Alice.Principal\n',
        )
        assert 'Alice.Teacher before Alice.Principal' in out
        assert 'Alice.Student before Alice.Teacher' in out
        with pytest.raises(ValueError):
            compile_time(
                'Alice became a student in 2024. Alice was a student before becoming a teacher.',
            )

    def test_gate(self: Self) -> None:
        """Enforce temporal language requirements."""
        for s in (EDUCATION, GEOMETRY, SPATIAL):
            with pytest.raises(ValueError):
                parse(s.replace('version: 1', compatibility_header(18)))


# !SECTION
