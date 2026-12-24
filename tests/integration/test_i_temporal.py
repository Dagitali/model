"""
:mod:`tests.integration.test_i_temporal` module.

Test temporal reasoning and spatial closure.

Notes
-----
Check interval boundaries, provenance and conflicting observations.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import Database, compile_time, decode_time, parse
from tests.support.cli import invoke
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = Path('examples/temporal')
ED = (ROOT / 'education.model').read_text()
G = (ROOT / 'geometry.model').read_text()
S = (ROOT / 'spatial.model').read_text()
Q = 'SELECT ?x FROM Education WHERE ?x is_a Student'
ALICE = [['Education.Alice']]


# !SECTION


# SECTION: TESTS


class TestTemporal:
    """Exercise temporal reasoning and spatial closure."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        request: pytest.FixtureRequest,
    ) -> None:
        """
        Prepare the temporal examples for each test.

        Parameters
        ----------
        request : pytest.FixtureRequest
            Register database cleanup before loading examples.
        """
        self.db = Database(':memory:')
        request.addfinalizer(self.db.close)

    def test_examples(self: Self) -> None:
        """Run the temporal examples."""
        for name, n in (
            ('geometry', 2),
            ('education', 2),
            ('spatial', 6),
            ('intervals', 7),
        ):
            code, out, err = invoke('prove', str(ROOT / (name + '.model')))
            assert code == 0, err + out
            assert out.count('PROVED goal') == n

    def test_dates(self: Self) -> None:
        """Parse calendar boundaries."""
        self.db.load(ED)
        for day, match in [
            ('2018-08-31', False),
            ('2018-09-01', True),
            ('2022-05-31', True),
            ('2022-06-01', False),
        ]:
            assert self.db.query(Q + ' AT ' + day)['rows'] == (ALICE if match else [])
        assert self.db.query(Q)['rows'] == []

    def test_invalid(self: Self) -> None:
        """Reject invalid interval input."""
        for v in ('2020-02-30', '2020-1-1', '2022-06-01', '2024-01-01'):
            with pytest.raises(ValueError):
                self.db.load(ED.replace('2018-09-01', v))
        assert self.db.history() == []

    def test_join(self: Self) -> None:
        """Join dated facts within their common interval."""
        self.db.load(ED)
        window = ' DURING 2018-01-01 TO 2026-01-01'
        assert self.db.query(Q + ' AND ?x is_a Teacher' + window)['rows'] == []
        assert self.db.query(Q + ' AND ?x is_a Person' + window)['rows'] == ALICE
        assert self.db.query(Q.replace('Student', 'Teacher') + window)['rows'] == ALICE
        with pytest.raises(ValueError):
            self.db.query(Q + ' DURING 2020-03-01 TO 2020-01-01')

    def test_count(self: Self) -> None:
        """Count facts at the requested time."""
        self.db.load(ED)
        q = 'SELECT COUNT(*) FROM Education WHERE ?x is_a Person DURING 2010-01-01 TO 2030-01-01'
        assert self.db.query(q)['rows'] == [[1]]
        assert self.db.query(q, plan=True)['snapshot_count'] == 4

    def test_bitemporal(self: Self) -> None:
        """Distinguish observation time from revision time."""
        first = self.db.load(ED)
        self.db.load(ED.replace('2018-09-01', '2021-09-01'))
        q = Q + ' AT 2020-01-01'
        assert self.db.query(q)['rows'] == []
        assert self.db.query(q.replace(' WHERE', ' AS OF 1 WHERE'))['rows'] == ALICE
        assert self.db.query(q, at=first['created'])['rows'] == ALICE
        self.db.revert('Education', 1)
        assert self.db.query(q)['rows'] == ALICE

    def test_provenance(self: Self) -> None:
        """Preserve the source of dated facts."""
        self.db.load(ED.replace('instances:\n  Alice: Person\n', ''))
        steps = self.db.why('Education', 'Alice is_a Person AT 2020-05-17')
        assert 'timeline' in steps[0]['reason']
        assert 'Student,Person' in steps[1]['reason']
        assert steps[0]['valid_until'] == '2022-06-01'
        with pytest.raises(ValueError):
            self.db.why('Education', 'Alice is_a Teacher AT 2020-05-17')

    def test_interval_overlap_conflict(self: Self) -> None:
        """Detect conflicting overlapping intervals."""
        src = ED.replace(
            '  Student:\n    is: Person',
            '  Student:\n    is: Person\n    disjoint_with: Teacher',
        )
        self.db.load(src)
        with pytest.raises(ValueError, match='CONTRADICTION'):
            self.db.load(src.replace('2024-09-01', '2021-09-01'))
        assert len(self.db.history()) == 1

    def test_context_assumptions(self: Self) -> None:
        """Limit assumptions to their context."""
        _, out, _ = invoke('prove', '-', source=G)
        first, second = out.split('PROVED goal Spherical')
        assert 'Euclidean [ParallelPostulate]' in first
        assert 'PositiveCurvature' not in first
        assert 'Spherical [PositiveCurvature]' in second
        assert 'ParallelPostulate' not in second

    def test_sibling_isolation(self: Self) -> None:
        """Isolate sibling contexts."""
        s = G.replace(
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
            source=G.replace(
                '    - TriangleAngleSum = 180',
                '    - TriangleAngleSum > 180',
            ),
        )
        assert code == 1
        assert 'REFUTED goal Euclidean' in out

    def test_context_errors(self: Self) -> None:
        """Reject invalid context declarations."""
        for s in (
            G.replace('extends: Geometry', 'extends: Missing'),
            G.replace('extends: Geometry', 'extends: Euclidean'),
            G.replace(
                '      - ParallelPostulate',
                '      - ParallelPostulate\n      - ¬MetricSpace',
            ),
        ):
            with pytest.raises(ValueError):
                parse(s)

    def test_spatial_closure(self: Self) -> None:
        """Compute spatial closure."""
        self.db.load(S.replace('prove:', '  - Plaza adjacent_to Hall\nprove:'))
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
                self.db.load(S.replace('prove:', f'  - {bad}\nprove:'))

    def test_recursive_time(self: Self) -> None:
        """Handle recursive temporal rules."""
        s = S + 'timeline:\n  Room:\n    Open:\n      at: 2024-02-29\n'
        self.db.load(s)
        q = 'SELECT ?x FROM Atlas WHERE Room inside+ ?x AND Room is_a Open DURING 2024-01-01 TO 2025-01-01 ORDER BY ?x DESC LIMIT 1'
        assert self.db.query(q)['rows'] == [['Atlas.Campus']]

    def test_roundtrip(self: Self) -> None:
        """Round-trip dated roles through controlled English."""
        for text in (
            'Alice was a student in 2020.',
            'Alice became a teacher in 2024.',
            'Alice was a student before becoming a teacher.',
            'Alice is currently a teacher.',
            'Alice was a teacher from 2020 until 2025.',
        ):
            s = compile_time(text, today='2026-12-21')['model']
            assert compile_time(decode_time(s))['model'] == (s)
        assert (
            '2026-12-21'
            in compile_time('Alice is currently a teacher.', today='2026-12-21')[
                'model'
            ]
        )

    def test_ordering(self: Self) -> None:
        """Check interval ordering constraints."""
        s = compile_time('Alice was a student before becoming a teacher.')['model']
        assert 'from:' not in s
        assert (
            invoke(
                'prove',
                '-',
                source=s + '\ntemporal:\n  - Alice.Student before Alice.Teacher',
            )[0]
            == 0
        )
        with pytest.raises(ValueError):
            parse(s + '\n  - Alice.Teacher before Alice.Student')

    def test_cli(self: Self) -> None:
        """Run temporal commands."""
        code, out, err = invoke(
            'understand',
            str(ROOT / 'alice.txt'),
            '--name',
            'AliceHistory',
        )
        assert code == 0, err
        assert out == (ROOT / 'alice.model').read_text()
        assert invoke('roundtrip', '-', source=out)[0] == 0
        with pytest.raises(ValueError):
            compile_time(
                'Alice was a teacher in 2020. Bob was a teacher in 2020. He was a teacher in 2021.',
            )

    def test_backup(self: Self) -> None:
        """Preserve history through backup."""
        self.db.load(ED)
        with TemporaryDirectory() as tmp:
            for i, op in enumerate((self.db.backup, self.db.migrate)):
                p = Path(tmp) / f'{i}.modeldb'
                op(p)
                with Database(p) as other:
                    assert other.query(Q + ' AT 2020-01-01')['rows'] == ALICE

    def test_undated_chain(self: Self) -> None:
        """Handle a chain of undated facts."""
        s = compile_time(
            'Alice was a student before becoming a teacher. Alice was a teacher before becoming a principal.',
        )['model']
        code, out, err = invoke(
            'prove',
            '-',
            source=s + '\ntemporal:\n  - Alice.Student before Alice.Principal\n',
        )
        assert code == 0, err
        assert 'Alice.Teacher before Alice.Principal' in out
        assert 'Alice.Student before Alice.Teacher' in out
        with pytest.raises(ValueError):
            compile_time(
                'Alice became a student in 2024. Alice was a student before becoming a teacher.',
            )

    def test_gate(self: Self) -> None:
        """Enforce temporal language requirements."""
        for s in (ED, G, S):
            with pytest.raises(ValueError):
                parse(s.replace('version: 1', compatibility_header(18)))


# !SECTION
