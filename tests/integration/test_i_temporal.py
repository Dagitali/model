"""
:mod:`tests.integration.test_i_temporal` module.

Test temporal reasoning and spatial closure.

Notes
-----
Check interval boundaries, provenance, and conflicting observations.
"""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest
import z3  # type: ignore[import-untyped]

from modellang_core import Database, compile_time, decode_time, parse
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_output, invoke_json
from tests.support.headers import compatibility_header
from tests.support.subtests import SubtestSuite

# SECTION: CONSTANTS


ROOT = EXAMPLES / 'temporal'
EDUCATION = (ROOT / 'education.model').read_text(encoding='utf8')
GEOMETRY = (ROOT / 'geometry.model').read_text(encoding='utf8')
SPATIAL = (ROOT / 'spatial.model').read_text(encoding='utf8')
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

    def test_bitemporal(self: Self) -> None:
        """Distinguish observation time from revision time."""
        first = self.db.load(EDUCATION)
        self.db.load(EDUCATION.replace('2018-09-01', '2021-09-01'))
        q = STUDENTS + ' AT 2020-01-01'
        assert self.db.query(q)['rows'] == []
        assert self.db.query(q.replace(' WHERE', ' AS OF 1 WHERE'))['rows'] == ALICE
        created = checked_field(first, 'created', str)
        assert self.db.query(q, at=created)['rows'] == ALICE
        self.db.revert('Education', 1)
        assert self.db.query(q)['rows'] == ALICE

    def test_count(self: Self) -> None:
        """Count facts at the requested time."""
        self.db.load(EDUCATION)
        q = 'SELECT COUNT(*) FROM Education WHERE ?x is_a Person DURING 2010-01-01 TO 2030-01-01'
        assert self.db.query(q)['rows'] == [[1]]
        assert self.db.query(q, plan=True)['snapshot_count'] == 4

    def test_dates(self: Self) -> None:
        """Parse calendar boundaries."""
        self.db.load(EDUCATION)
        for day, expected in [
            ('2018-08-31', []),
            ('2018-09-01', ALICE),
            ('2022-05-31', ALICE),
            ('2022-06-01', []),
        ]:
            assert self.db.query(f'{STUDENTS} AT {day}')['rows'] == expected, day
        assert self.db.query(STUDENTS)['rows'] == []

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

    @pytest.mark.parametrize(
        'declaration',
        [
            'at: 2023-02-29',
            'from: 2023-02-29\n      until: present',
            'until: 2023-02-29\n      from: 2020-01-01',
        ],
    )
    def test_invalid_date_location(
        self: Self,
        declaration: str,
    ) -> None:
        """
        Report the invalid date at its field in a timeline.

        Parameters
        ----------
        declaration : str
            Single day or interval beginning with an invalid date field.
        """
        source = EDUCATION.replace(
            'from: 2018-09-01\n      until: 2022-06-01',
            declaration,
        )
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        line = source.splitlines()[error['line'] - 1]
        assert line[error['column'] - 1 :] == declaration.splitlines()[0]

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

    @pytest.mark.parametrize(
        ('date', 'reason'),
        [
            ('2020-02-30', r'day .*range'),
            ('2020-1-1', 'expected YYYY-MM-DD'),
            ('2022-06-01', 'empty or reversed interval'),
            ('2024-01-01', 'empty or reversed interval'),
        ],
    )
    def test_invalid(
        self: Self,
        date: str,
        reason: str,
    ) -> None:
        """
        Reject invalid interval input without recording a revision.

        Parameters
        ----------
        date : str
            Replacement start date for the student interval.
        reason : str
            Pattern matching the expected validation error.
        """
        with pytest.raises(ValueError, match=reason):
            self.db.load(EDUCATION.replace('2018-09-01', date))
        assert self.db.history() == []

    def test_join(self: Self) -> None:
        """Join dated facts within their common interval."""
        self.db.load(EDUCATION)
        window = ' DURING 2018-01-01 TO 2026-01-01'
        assert self.db.query(STUDENTS + ' AND ?x is_a Teacher' + window)['rows'] == []
        assert self.db.query(STUDENTS + ' AND ?x is_a Person' + window)['rows'] == ALICE
        teachers = STUDENTS.replace('Student', 'Teacher')
        assert self.db.query(teachers + window)['rows'] == ALICE
        with pytest.raises(ValueError, match='empty or reversed query window'):
            self.db.query(STUDENTS + ' DURING 2020-03-01 TO 2020-01-01')

    def test_provenance(self: Self) -> None:
        """Preserve the source of dated facts."""
        self.db.load(EDUCATION.replace('instances:\n  Alice: Person\n', ''))
        steps = self.db.why('Education', 'Alice is_a Person AT 2020-05-17')
        assert 'timeline' in checked_field(steps[0], 'reason', str)
        assert 'Student,Person' in checked_field(steps[1], 'reason', str)
        assert steps[0]['valid_until'] == '2022-06-01'
        with pytest.raises(ValueError, match='fact is not valid on this day'):
            self.db.why('Education', 'Alice is_a Teacher AT 2020-05-17')

    def test_recursive_time(self: Self) -> None:
        """Handle recursive temporal rules."""
        s = SPATIAL + 'timeline:\n  Room:\n    Open:\n      at: 2024-02-29\n'
        self.db.load(s)
        q = 'SELECT ?x FROM Atlas WHERE Room inside+ ?x AND Room is_a Open DURING 2024-01-01 TO 2025-01-01 ORDER BY ?x DESC LIMIT 1'
        assert self.db.query(q)['rows'] == [['Atlas.Campus']]

    def test_spatial_closure(self: Self) -> None:
        """Compute spatial closure."""
        self.db.load(SPATIAL.replace('prove:', '  - Plaza adjacent_to Hall\nprove:'))
        query = 'SELECT ?x FROM Atlas WHERE '
        adjacent = self.db.query(query + 'Building adjacent_to ?x')
        inside = self.db.query(query + 'Room inside ?x')
        assert adjacent['rows'] == [['Atlas.Plaza']]
        assert inside['rows'] == [['Atlas.Building'], ['Atlas.Campus']]

    @pytest.mark.parametrize(
        ('declarations', 'column', 'message'),
        [
            ('Missing: [inside]', 3, 'Missing: expected class'),
            ('Place: [inside, near]', 19, "unknown spatial predicate 'near'"),
            ('Place: [above]', 3, 'below already denotes a class'),
            (
                'Place: [inside]\n  Site: [inside]',
                3,
                'duplicate spatial predicate inside',
            ),
            (
                'Place: [inside]\n  Site: [contains]',
                3,
                'duplicate spatial predicate contains',
            ),
        ],
    )
    def test_spatial_declaration_errors(
        self: Self,
        declarations: str,
        column: int,
        message: str,
    ) -> None:
        """
        Locate spatial errors on the domain that requested the relation.

        Parameters
        ----------
        declarations : str
            Spatial declarations ending in an invalid domain or relation.
        column : int
            One-based location of the declaration or unknown name.
        message : str
            Expected diagnostic detail.
        """
        source = f"""ontology: Atlas
version: 1
classes:
  - Place
  - Site
  - below
spatial:
  {declarations}
"""
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['line'] == len(source.splitlines())
        assert error['column'] == column
        assert message in error['message']

    def test_spatial_errors(self: Self) -> None:
        """Detect incompatible spatial facts."""
        for bad in (
            'Campus inside Room',
            'Room intersects Plaza',
            'Plaza intersects Room',
            'Plaza above Hall',
            'Room adjacent_to Room',
        ):
            with pytest.raises(ValueError, match='spatial'):
                self.db.load(SPATIAL.replace('prove:', f'  - {bad}\nprove:'))

    @pytest.mark.parametrize(
        ('spatial', 'ordinary'),
        [('disjoint_from', 'intersects'), ('intersects', 'disjoint_from')],
    )
    def test_spatial_opt_in(
        self: Self,
        spatial: str,
        ordinary: str,
    ) -> None:
        """
        Apply spatial rules only to predicates declared as spatial.

        Parameters
        ----------
        spatial : str
            Symmetric relation opted into spatial reasoning.
        ordinary : str
            Directed relation whose name also occurs in the spatial vocabulary.
        """
        self.db.load(f"""ontology: Atlas
version: 1
classes:
  - Place
relations:
  {ordinary}:
    domain: Place
    range: Place
spatial:
  Place: [{spatial}]
instances:
  Place: [Room, Hall]
facts:
  - Room intersects Hall
  - Room disjoint_from Hall
""")
        query = 'SELECT ?x FROM Atlas WHERE Hall '
        assert self.db.query(f'{query}{spatial} ?x')['rows'] == [['Atlas.Room']]
        assert self.db.query(f'{query}{ordinary} ?x')['rows'] == []


class TestTemporalExamples(SubtestSuite):
    """Check temporal commands and language round trips."""

    def test_cli(self: Self) -> None:
        """Run temporal commands."""
        out = cli_output('understand', ROOT / 'alice.txt', '--name', 'AliceHistory')
        assert out == (ROOT / 'alice.model').read_text(encoding='utf8')
        cli_output('roundtrip', '-', source=out)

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

    def test_gate(self: Self) -> None:
        """Enforce temporal language requirements."""
        for s, section in [
            (EDUCATION, 'timeline'),
            (GEOMETRY, 'contexts'),
            (SPATIAL, 'spatial'),
        ]:
            with pytest.raises(ValueError, match=f'unknown section {section}'):
                parse(s.replace('version: 1', compatibility_header(18)))

    def test_invalid_intervals(self: Self) -> None:
        """Distinguish bad orderings, invalid goals, and missing events."""
        source = checked_field(compile_time(ORDERED), 'model', str)
        goal = source + '\ntemporal:\n  - Alice.Student '
        for text, message in (
            (source.replace('before', 'after'), 'ordering expects'),
            (goal + 'follows Alice.Teacher', 'invalid temporal goal'),
            (goal + 'before Missing', 'unknown interval'),
        ):
            with (
                self.subtests.test(reason=message),
                pytest.raises(
                    ValueError,
                    match=rf'^line {len(text.splitlines())}: {message}',
                ),
            ):
                parse(text)

    def test_lossy_english(self: Self) -> None:
        """Reject non-temporal facts and ordering across subjects."""
        text = 'Alice was a student in 2020. Bob was a teacher in 2024.'
        source = checked_field(compile_time(text), 'model', str)
        with pytest.raises(ValueError, match='one subject'):
            decode_time(source + '\nordering:\n  - Alice.Student before Bob.Teacher')
        with pytest.raises(ValueError, match='expected a timeline'):
            decode_time(SPATIAL)
        with pytest.raises(ValueError, match='cannot preserve'):
            decode_time(EDUCATION)

    def test_ordering(self: Self) -> None:
        """Check interval ordering constraints."""
        s = checked_field(compile_time(ORDERED), 'model', str)
        assert 'from:' not in s
        goal = 'Alice.Student before Alice.Teacher'
        query = f'\ntemporal:\n  - {goal}'
        assert f'PROVED goal {goal}' in cli_output('prove', '-', source=s + query)
        undated = s.partition('ordering:')[0]
        output = cli_output('prove', '-', source=undated + query, expected=1)
        assert f'UNKNOWN goal {goal}' in output
        with pytest.raises(
            ValueError,
            match='inconsistent or inconclusive temporal order',
        ):
            parse(s + '\n  - Alice.Teacher before Alice.Student')

    def test_refuted(self: Self) -> None:
        """Refute an invalid temporal claim."""
        source = GEOMETRY.replace(
            '- TriangleAngleSum = 180',
            '- TriangleAngleSum > 180',
        )
        assert 'REFUTED goal Euclidean' in cli_output(
            'prove',
            '-',
            source=source,
            expected=1,
        )

    def test_reordered_bounds(self: Self) -> None:
        """Resolve reversed field order in both kinds of dated declaration."""
        source = """ontology: Dates
version: 1
intervals:
  Term:
    until: 2024-03-01
    from: 2024-02-29
timeline:
  Alice:
    Student:
      until: 2024-03-01
      from: 2024-02-29
temporal:
  - Alice.Student equals Term
"""
        output = cli_output('prove', '-', source=source)
        assert 'PROVED goal Alice.Student equals Term' in output

    def test_undated_block(self: Self) -> None:
        """Reject a date hidden beneath an undated marker at its source."""
        source = """ontology: Dates
version: 1
timeline:
  Alice:
    Student:
      undated
        at: 2024-02-29
"""
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert (error['code'], error['line'], error['column']) == ('E001', 6, 7)
        assert 'unexpected nested block' in error['message']

    def test_undated_chain(self: Self) -> None:
        """Handle a chain of undated facts."""
        story = f'{ORDERED} Alice was a teacher before becoming a principal.'
        s = checked_field(compile_time(story), 'model', str)
        query = '\ntemporal:\n  - Alice.Student before Alice.Principal\n'
        out = cli_output('prove', '-', source=s + query)
        assert 'Alice.Teacher before Alice.Principal' in out
        assert 'Alice.Student before Alice.Teacher' in out
        with pytest.raises(ValueError, match='inconsistent or inconclusive'):
            compile_time(f'Alice became a student in 2024. {ORDERED}')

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

    @pytest.mark.parametrize('example', ['geometry', 'intervals'])
    def test_timeout(
        self: Self,
        example: str,
    ) -> None:
        """
        Report interrupted interval and context goals without proof support.

        Parameters
        ----------
        example : str
            Example with scoped proof requests.
        """
        check = z3.Solver.check

        def interrupt_goal(solver: z3.Solver) -> z3.CheckSatResult:
            """
            Keep premise checks real and interrupt temporary claims.

            Parameters
            ----------
            solver : z3.Solver
                Solver checking the premises or a scoped goal.

            Returns
            -------
            z3.CheckSatResult
                Actual consistency result or simulated interruption.
            """
            return z3.unknown if solver.num_scopes() else check(solver)

        with (
            patch.object(z3.Solver, 'check', interrupt_goal),
            patch.object(z3.Solver, 'reason_unknown', return_value='timeout'),
        ):
            output = cli_output('prove', ROOT / f'{example}.model', expected=1)
        assert 'INCONCLUSIVE goal ' in output
        assert '(timeout)' in output
        assert 'UNKNOWN goal' not in output
        assert 'support:' not in output


# !SECTION
