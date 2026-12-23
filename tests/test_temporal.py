"""
:mod:`tests.test_temporal` module.

Test temporal reasoning and spatial closure.

Notes
-----
Check interval boundaries, provenance and conflicting observations.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Database, compile_time, decode_time, parse
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path('examples/temporal')
ED = (ROOT / 'education.model').read_text()
G = (ROOT / 'geometry.model').read_text()
S = (ROOT / 'spatial.model').read_text()
Q = 'SELECT ?x FROM Education WHERE ?x is_a Student'
ALICE = [['Education.Alice']]


# !SECTION


# SECTION: TESTS


class TemporalTests(TestCase):
    """Exercise temporal reasoning and spatial closure."""

    def setUp(self):
        """Prepare the temporal examples for each test."""
        self.db = Database(':memory:')
        self.addCleanup(self.db.close)

    def test_examples(self):
        """Run the temporal examples."""
        for name, n in (
            ('geometry', 2),
            ('education', 2),
            ('spatial', 6),
            ('intervals', 7),
        ):
            code, out, err = invoke('prove', str(ROOT / (name + '.model')))
            self.assertEqual(code, 0, err + out)
            self.assertEqual(out.count('PROVED goal'), n)

    def test_dates(self):
        """Parse calendar boundaries."""
        self.db.load(ED)
        for day, match in [
            ('2018-08-31', False),
            ('2018-09-01', True),
            ('2022-05-31', True),
            ('2022-06-01', False),
        ]:
            self.assertEqual(
                self.db.query(Q + ' AT ' + day)['rows'],
                ALICE if match else [],
            )
        self.assertEqual(self.db.query(Q)['rows'], [])

    def test_invalid(self):
        """Reject invalid interval input."""
        for v in ('2020-02-30', '2020-1-1', '2022-06-01', '2024-01-01'):
            with self.assertRaises(ValueError):
                self.db.load(ED.replace('2018-09-01', v))
        self.assertEqual(self.db.history(), [])

    def test_join(self):
        """Join dated facts within their common interval."""
        self.db.load(ED)
        window = ' DURING 2018-01-01 TO 2026-01-01'
        self.assertEqual(self.db.query(Q + ' AND ?x is_a Teacher' + window)['rows'], [])
        self.assertEqual(
            self.db.query(Q + ' AND ?x is_a Person' + window)['rows'],
            ALICE,
        )
        self.assertEqual(
            self.db.query(Q.replace('Student', 'Teacher') + window)['rows'],
            ALICE,
        )
        with self.assertRaises(ValueError):
            self.db.query(Q + ' DURING 2020-03-01 TO 2020-01-01')

    def test_count(self):
        """Count facts at the requested time."""
        self.db.load(ED)
        q = 'SELECT COUNT(*) FROM Education WHERE ?x is_a Person DURING 2010-01-01 TO 2030-01-01'
        self.assertEqual(self.db.query(q)['rows'], [[1]])
        self.assertEqual(self.db.query(q, plan=True)['snapshot_count'], 4)

    def test_bitemporal(self):
        """Distinguish observation time from revision time."""
        first = self.db.load(ED)
        self.db.load(ED.replace('2018-09-01', '2021-09-01'))
        q = Q + ' AT 2020-01-01'
        self.assertEqual(self.db.query(q)['rows'], [])
        self.assertEqual(
            self.db.query(q.replace(' WHERE', ' AS OF 1 WHERE'))['rows'],
            ALICE,
        )
        self.assertEqual(self.db.query(q, at=first['created'])['rows'], ALICE)
        self.db.revert('Education', 1)
        self.assertEqual(self.db.query(q)['rows'], ALICE)

    def test_provenance(self):
        """Preserve the source of dated facts."""
        self.db.load(ED.replace('instances:\n  Alice: Person\n', ''))
        steps = self.db.why('Education', 'Alice is_a Person AT 2020-05-17')
        self.assertIn('timeline', steps[0]['reason'])
        self.assertIn('Student,Person', steps[1]['reason'])
        self.assertEqual(steps[0]['valid_until'], '2022-06-01')
        with self.assertRaises(ValueError):
            self.db.why('Education', 'Alice is_a Teacher AT 2020-05-17')

    def test_interval_overlap_conflict(self):
        """Detect conflicting overlapping intervals."""
        src = ED.replace(
            '  Student:\n    is: Person',
            '  Student:\n    is: Person\n    disjoint_with: Teacher',
        )
        self.db.load(src)
        with self.assertRaisesRegex(ValueError, 'CONTRADICTION'):
            self.db.load(src.replace('2024-09-01', '2021-09-01'))
        self.assertEqual(len(self.db.history()), 1)

    def test_context_assumptions(self):
        """Limit assumptions to their context."""
        _, out, _ = invoke('prove', '-', source=G)
        first, second = out.split('PROVED goal Spherical')
        self.assertIn('Euclidean [ParallelPostulate]', first)
        self.assertNotIn('PositiveCurvature', first)
        self.assertIn('Spherical [PositiveCurvature]', second)
        self.assertNotIn('ParallelPostulate', second)

    def test_sibling_isolation(self):
        """Isolate sibling contexts."""
        s = G.replace(
            '  Euclidean:\n    - TriangleAngleSum = 180',
            '  Euclidean:\n    - PositiveCurvature',
        )
        code, out, _ = invoke('prove', '-', source=s)
        self.assertEqual(code, 1)
        self.assertIn('REFUTED goal Euclidean / PositiveCurvature', out)
        s = s.replace(
            '    - PositiveCurvature\nprove:',
            '    - PositiveCurvature\n      - Globe\nprove:',
        ).replace('    - PositiveCurvature\n  Spherical:', '    - Globe\n  Spherical:')
        code, out, _ = invoke('prove', '-', source=s)
        self.assertEqual(code, 1)
        self.assertIn('UNKNOWN goal Euclidean / Globe', out)

    def test_refuted(self):
        """Refute an invalid temporal claim."""
        code, out, _ = invoke(
            'prove',
            '-',
            source=G.replace(
                '    - TriangleAngleSum = 180',
                '    - TriangleAngleSum > 180',
            ),
        )
        self.assertEqual(code, 1)
        self.assertIn('REFUTED goal Euclidean', out)

    def test_context_errors(self):
        """Reject invalid context declarations."""
        for s in (
            G.replace('extends: Geometry', 'extends: Missing'),
            G.replace('extends: Geometry', 'extends: Euclidean'),
            G.replace(
                '      - ParallelPostulate',
                '      - ParallelPostulate\n      - ¬MetricSpace',
            ),
        ):
            with self.assertRaises(ValueError):
                parse(s)

    def test_spatial_closure(self):
        """Compute spatial closure."""
        self.db.load(S.replace('prove:', '  - Plaza adjacent_to Hall\nprove:'))
        self.assertEqual(
            self.db.query('SELECT ?x FROM Atlas WHERE Building adjacent_to ?x')['rows'],
            [['Atlas.Plaza']],
        )
        self.assertEqual(
            self.db.query('SELECT ?x FROM Atlas WHERE Room inside ?x')['rows'],
            [['Atlas.Building'], ['Atlas.Campus']],
        )

    def test_spatial_errors(self):
        """Detect incompatible spatial facts."""
        for bad in ('Campus inside Room', 'Room intersects Plaza', 'Plaza above Hall'):
            with self.assertRaisesRegex(ValueError, 'spatial'):
                self.db.load(S.replace('prove:', f'  - {bad}\nprove:'))

    def test_recursive_time(self):
        """Handle recursive temporal rules."""
        s = S + 'timeline:\n  Room:\n    Open:\n      at: 2024-02-29\n'
        self.db.load(s)
        q = 'SELECT ?x FROM Atlas WHERE Room inside+ ?x AND Room is_a Open DURING 2024-01-01 TO 2025-01-01 ORDER BY ?x DESC LIMIT 1'
        self.assertEqual(self.db.query(q)['rows'], [['Atlas.Campus']])

    def test_roundtrip(self):
        """Round-trip dated roles through controlled English."""
        for text in (
            'Alice was a student in 2020.',
            'Alice became a teacher in 2024.',
            'Alice was a student before becoming a teacher.',
            'Alice is currently a teacher.',
            'Alice was a teacher from 2020 until 2025.',
        ):
            s = compile_time(text, today='2026-12-21')['model']
            self.assertEqual(compile_time(decode_time(s))['model'], s)
        self.assertIn(
            '2026-12-21',
            compile_time('Alice is currently a teacher.', today='2026-12-21')['model'],
        )

    def test_ordering(self):
        """Check interval ordering constraints."""
        s = compile_time('Alice was a student before becoming a teacher.')['model']
        self.assertNotIn('from:', s)
        self.assertEqual(
            invoke(
                'prove',
                '-',
                source=s + '\ntemporal:\n  - Alice.Student before Alice.Teacher',
            )[0],
            0,
        )
        with self.assertRaises(ValueError):
            parse(s + '\n  - Alice.Teacher before Alice.Student')

    def test_cli(self):
        """Run temporal commands."""
        code, out, err = invoke(
            'understand',
            str(ROOT / 'alice.txt'),
            '--name',
            'AliceHistory',
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(out, (ROOT / 'alice.model').read_text())
        self.assertEqual(invoke('roundtrip', '-', source=out)[0], 0)
        with self.assertRaises(ValueError):
            compile_time(
                'Alice was a teacher in 2020. Bob was a teacher in 2020. He was a teacher in 2021.',
            )

    def test_backup(self):
        """Preserve history through backup."""
        self.db.load(ED)
        with TemporaryDirectory() as tmp:
            for i, op in enumerate((self.db.backup, self.db.migrate)):
                p = Path(tmp) / f'{i}.modeldb'
                op(p)
                with Database(p) as other:
                    self.assertEqual(other.query(Q + ' AT 2020-01-01')['rows'], ALICE)

    def test_undated_chain(self):
        """Handle a chain of undated facts."""
        s = compile_time(
            'Alice was a student before becoming a teacher. Alice was a teacher before becoming a principal.',
        )['model']
        code, out, err = invoke(
            'prove',
            '-',
            source=s + '\ntemporal:\n  - Alice.Student before Alice.Principal\n',
        )
        self.assertEqual(code, 0, err)
        self.assertIn('Alice.Teacher before Alice.Principal', out)
        self.assertIn('Alice.Student before Alice.Teacher', out)
        with self.assertRaises(ValueError):
            compile_time(
                'Alice became a student in 2024. Alice was a student before becoming a teacher.',
            )

    def test_gate(self):
        """Enforce temporal language requirements."""
        for s in (ED, G, S):
            with self.assertRaises(ValueError):
                parse(s.replace('version: 1', compatibility_header(18)))


# !SECTION
