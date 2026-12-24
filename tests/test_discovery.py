"""
:mod:`tests.test_discovery` module.

Test conjecture generation and refutation.

Notes
-----
Check that confidence alone cannot establish a proof.
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core import Database, close, discover, parse
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'examples/discovery'
G = (D / 'geometry.model').read_text()
S = (D / 'sequences.model').read_text()
R = (D / 'relations.model').read_text()
Q = 'What relationships can you discover between squares, rectangles, rhombuses and parallelograms?'
OPEN = """ontology: Sample
version: 1
classes:
  - A
  - B
instances:
  Item: A
discover:
  relationships:
    - implication
"""


# !SECTION


# SECTION: FUNCTIONS


def find(rows, *classes):
    """
    Locate the discovery result for the requested classes.

    Parameters
    ----------
    rows : sequence
        Records in the order in which they are processed.
    *classes : str
        Classes characterizing the requested conjecture.

    Returns
    -------
    dict
        First record matching the requested class list.
    """
    return next(r for r in rows if r.get('classes') == list(classes))


# !SECTION


# SECTION: TESTS


class Discovery(unittest.TestCase):
    """Exercise conjecture generation and refutation."""

    @classmethod
    def setUpClass(cls):
        """Load the shared discovery fixture."""
        cls.rows = discover(G, prove=True)

    def test_refutation(self):
        """Refute a candidate conjecture."""
        r = find(self.rows, 'Rectangle', 'Square')
        self.assertEqual(
            (r['status'], r['name'], r['confidence']),
            ('REFUTED', 'rectangle_is_square', '1/2'),
        )
        self.assertEqual(r['counterexample']['individual'], 'Geometry.Panel')
        self.assertIn(
            ['Geometry.width', 'Geometry.Panel', '4'],
            r['counterexample']['facts'],
        )
        self.assertIn('equal_sides', r['dependencies'])
        self.assertEqual(len({r['statement'] for r in self.rows}), len(self.rows))

    def test_intersection(self):
        """Find overlapping class memberships."""
        r = find(self.rows, 'Square', 'Rectangle', 'Rhombus')
        self.assertEqual(r['status'], 'PROVED')
        self.assertIn('intersection', r['dependencies'])
        no_axiom = G[: G.index('axioms:')] + G[G.index('rules:') :]
        self.assertEqual(
            find(discover(no_axiom, prove=True), 'Square', 'Rectangle', 'Rhombus')[
                'status'
            ],
            'UNKNOWN',
        )

    def test_redundancy_and_inheritance(self):
        """Separate redundant proposals from inheritance."""
        self.assertEqual(find(self.rows, 'Square', 'Rectangle')['status'], 'REDUNDANT')
        self.assertEqual(find(self.rows, 'Square', 'Quadrilateral')['status'], 'PROVED')
        rows = discover(G.replace('    - implication\n', '').split('conjectures:')[0])
        self.assertEqual(find(rows, 'Square', 'Quadrilateral')['kind'], 'inheritance')

    def test_confidence_is_not_proof(self):
        """Keep confidence scores distinct from proof verdicts."""
        r = find(self.rows, 'Parallelogram', 'Rectangle')
        self.assertEqual((r['confidence'], r['status']), ('1', 'UNKNOWN'))
        self.assertEqual(
            find(discover(G), 'Parallelogram', 'Rectangle')['status'],
            'SUPPORTED',
        )

    def test_open_world(self):
        """Preserve uncertainty for incomplete observations."""
        rows = discover(OPEN)
        self.assertEqual(find(rows, 'A', 'B')['status'], 'PROPOSED')
        self.assertIsNone(find(rows, 'B', 'A')['confidence'])
        self.assertEqual({r['status'] for r in discover(OPEN, prove=True)}, {'UNKNOWN'})

    def test_no_assumption(self):
        """Keep proposed conclusions out of the premises."""
        src = (
            OPEN.split('discover:')[0]
            + 'conjectures:\n  wish:\n    statement: B(Item)\n'
        )
        self.assertEqual(discover(src, prove=True)[0]['status'], 'UNKNOWN')
        _, facts, rules, _ = parse(src)
        self.assertNotIn(('isa', 'Sample.Item', 'Sample.B'), close(facts, rules)[0])

    def test_inconsistent(self):
        """Detect an inconsistent discovery theory."""
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            discover(OPEN + 'axioms:\n  impossible: ¬A(Item)\n', prove=True)

    def test_relation(self):
        """Generate relationship candidates."""
        rows = discover(R, prove=True)
        self.assertEqual({r['kind'] for r in rows}, {'symmetry', 'transitivity'})
        self.assertTrue(
            all(r['status'] == 'PROVED' and r['confidence'] == '1' for r in rows),
        )
        self.assertEqual(rows[1]['support'], 27)

    def test_question(self):
        """Ask about a particular candidate."""
        rows = discover(G, question=Q)
        self.assertTrue(rows)
        self.assertFalse(any('Quadrilateral' in r['classes'] for r in rows))
        self.assertEqual(find(rows, 'Rectangle', 'Square')['status'], 'REFUTED')
        for q in (Q.replace('squares', 'circles'), 'Find all the shapes'):
            with self.assertRaises(ValueError):
                discover(G, question=q)

    def test_triangular(self):
        """Identify the triangular sequence."""
        rows = discover(S, prove=True)
        self.assertEqual(
            [r['kind'] for r in rows],
            ['differences', 'recurrence', 'polynomial'],
        )
        self.assertTrue(
            all(r['prediction'] == '36' and r['status'] == 'SUPPORTED' for r in rows),
        )
        self.assertIn('n*(n + 1)/2', rows[-1]['statement'])

    def test_patterns(self):
        """Compare candidate sequence patterns."""
        for terms, next_value in [
            ([0, 1, 1, 2, 3, 5], '8'),
            ([8, 4, 2, 1], '1/2'),
            ([-3, -1, 1, 3], '5'),
            ([2, 2, 2], '2'),
        ]:
            rows = discover(S.replace('[1, 3, 6, 10, 15, 21, 28]', str(terms)))
            self.assertTrue(rows)
            self.assertEqual({r['prediction'] for r in rows}, {next_value})

    def test_no_interpolation_from_single_difference(self):
        """Require enough differences to justify interpolation."""
        self.assertEqual(
            discover(S.replace('[1, 3, 6, 10, 15, 21, 28]', '[1,3,8]')),
            [],
        )

    def test_input_errors(self):
        """Reject malformed discovery inputs."""
        for src in (
            S.replace('version: 1', compatibility_header(21)),
            S.replace('1, 3', 'x, 3'),
            S.replace('differences', 'random'),
            S.replace('triangular:', 'missing:', 1),
            G.replace('automatic', 'assume'),
            G.replace('scope: Quadrilateral', 'scope: Unknown'),
            G.replace('Square(?x)\n    strategy', 'Bogus(?x)\n    strategy'),
        ):
            with self.subTest(src=src), self.assertRaises(ValueError):
                parse(src)

    def test_persistence(self):
        """Store and retrieve discovery results."""
        with TemporaryDirectory() as d:
            p = Path(d) / 'example.modeldb'
            with Database(p, create=True) as db:
                db.load(
                    G.replace('  Panel: Rectangle\n', '').replace(
                        '  Panel:\n    width: 4\n    height: 3\n',
                        '',
                    ),
                )
                db.load(G)
            with Database(p) as db:
                q = 'DISCOVER CONJECTURES FROM Geometry'
                self.assertEqual(
                    db.query(q + ' AS OF 1')['rows'][0]['status'],
                    'UNKNOWN',
                )
                self.assertEqual(db.query(q)['rows'][0]['status'], 'REFUTED')
                db.revert('Geometry', 1)
                self.assertEqual(db.query(q)['rows'], db.query(q, at=1)['rows'])

    def test_query(self):
        """Query stored conjectures."""
        with Database(':memory:') as db:
            db.load(G)
            q = 'DISCOVER IMPLICATIONS FROM Geometry WHERE confidence >= 0.95 ORDER BY support DESC'
            rows = db.query(q)['rows']
            self.assertTrue(rows)
            self.assertTrue(all(r['confidence'] == '1' for r in rows))
            self.assertEqual(db.query(q + ' LIMIT 2')['rows'], rows[:2])
            self.assertIn('plan', db.query(q, plan=True))
            self.assertTrue(db.query('DISCOVER INHERITANCE FROM Geometry')['rows'])
            with self.assertRaises(ValueError):
                db.query(q.replace('0.95', '1.01'))
            with self.assertRaises(ValueError):
                db.query('DISCOVER ALL FROM Geometry AS OF 1', at=1)

    def test_cli(self):
        """Run discovery commands."""
        for action, file, status in [
            ('conjecture', 'sequences', 'SUPPORTED'),
            ('refute', 'geometry', 'REFUTED'),
        ]:
            output = subprocess.check_output(
                [
                    sys.executable,
                    str(ROOT / 'model.py'),
                    action,
                    str(D / (file + '.model')),
                    '--json',
                ],
            )
            self.assertEqual({r['status'] for r in json.loads(output)}, {status})


# !SECTION
