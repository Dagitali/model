import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

from modellang_core import Database, parse, run, search_proofs
from modellang_core.editor import Doc
from tests.support.headers import compatibility_header

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'examples' / 'search'
G = (D / 'geometry.model').read_text()
L = (D / 'logic.model').read_text()
OPEN = (D / 'open.model').read_text()
A = (D / 'arithmetic.model').read_text()
HEADER = """ontology: Example
version: 1
classes:
  - A
  - B
  - C
instances:
  Item: A
"""


class SearchTests(unittest.TestCase):
    def test_local_steps(self):
        row = search_proofs(G, goal='square_polygon')[0]
        self.assertEqual(row['status'], 'PROVED')
        self.assertEqual(row['method'], 'backward chaining')
        self.assertEqual(
            [s['role'] for s in row['steps']],
            ['local lemma'] * 3 + ['conclusion'],
        )
        self.assertEqual(len(row['selected']), 4)
        self.assertFalse(any('Otter' in p or 'Tile' in p for p in row['selected']))
        self.assertEqual(row['checks'], 8)

    def test_theorem_selection(self):
        r = search_proofs(G, goal='Geometry.tile_shape')[0]
        self.assertIn('theorem Geometry.square_polygon', r['selected'])
        self.assertEqual(r['prerequisites'][0]['status'], 'PROVED')
        self.assertEqual(len(r['steps']), 1)

    def test_numerical_strategies(self):
        rows = search_proofs(A)
        self.assertEqual(
            [r['method'] for r in rows],
            ['induction', 'cases', 'contradiction'],
        )
        self.assertEqual([s['role'] for s in rows[0]['steps']], ['base', 'successor'])
        self.assertTrue(all(r['status'] == 'PROVED' for r in rows))

    def test_logic_strategies(self):
        rows = search_proofs(L)
        self.assertEqual(rows[1]['method'], 'contraposition')
        self.assertEqual(rows[2]['method'], 'conjunction')
        self.assertEqual(len(rows[2]['steps']), 2)

    def test_equivalence(self):
        src = (
            HEADER
            + 'axioms:\n  ab: ∀ ?x. A(?x) ⇒ B(?x)\n  ba: ∀ ?x. B(?x) ⇒ A(?x)\ntheorems:\n  same: ∀ ?x. A(?x) ⇔ B(?x)\n'
        )
        r = search_proofs(src)[0]
        self.assertEqual(r['method'], 'equivalence')
        self.assertEqual(len(r['steps']), 2)
        self.assertEqual(
            search_proofs(src.replace('  ba: ∀ ?x. B(?x) ⇒ A(?x)\n', ''))[0]['status'],
            'UNKNOWN',
        )

    def test_multiple_inputs(self):
        src = (
            HEADER
            + 'axioms:\n  ab: ∀ ?x. A(?x) ⇒ B(?x)\n  abc: ∀ ?x. A(?x) ∧ B(?x) ⇒ C(?x)\ntheorems:\n  item_c: C(Item)\n'
        )
        r = search_proofs(src)[0]
        self.assertEqual(r['method'], 'backward chaining')
        self.assertIn('step 1', r['steps'][-1]['using'])

    def test_refute(self):
        r = search_proofs(HEADER + 'theorems:\n  false_claim: ¬A(Item)\n')[0]
        self.assertEqual(r['status'], 'REFUTED')
        self.assertEqual(r['steps'][0]['role'], 'refutation')

    def test_wrong_natural_base(self):
        r = search_proofs(HEADER + 'theorems:\n  false_claim: ∀ ?n: Natural. ?n > 0\n')[
            0
        ]
        self.assertEqual(r['status'], 'REFUTED')
        self.assertEqual(r['attempts'][0], 'induction')

    def test_missing_premise(self):
        self.assertEqual(search_proofs(OPEN)[0]['status'], 'UNKNOWN')

    def test_circular_rules(self):
        src = (
            HEADER
            + 'axioms:\n  bc: ∀ ?x. B(?x) ⇒ C(?x)\n  cb: ∀ ?x. C(?x) ⇒ B(?x)\ntheorems:\n  wish: C(Item)\n'
        )
        self.assertEqual(search_proofs(src)[0]['status'], 'UNKNOWN')

    def test_no_leak(self):
        src = (
            HEADER
            + 'axioms:\n  bc: ∀ ?x. B(?x) ⇒ C(?x)\ntheorems:\n  ok: B(Item) ⇒ C(Item)\n  impossible: C(Item)\n'
        )
        self.assertEqual(
            [r['status'] for r in search_proofs(src)],
            ['PROVED', 'UNKNOWN'],
        )

    def test_unproved_helper_not_used(self):
        src = HEADER + 'lemmas:\n  assume_b: B(Item)\ntheorems:\n  again: B(Item)\n'
        rows = search_proofs(src)
        self.assertEqual([r['status'] for r in rows], ['UNKNOWN', 'UNKNOWN'])
        self.assertFalse(rows[-1]['selected'])

    def test_inconsistent_input(self):
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            search_proofs(
                HEADER
                + 'axioms:\n  contradiction: ¬A(Item)\ntheorems:\n  arbitrary: C(Item)\n',
            )

    def test_short_budget_cannot_skip_replay(self):
        for b in (1, 3, 7):
            row = search_proofs(G, goal='square_polygon', budget=b)[0]
            self.assertEqual(
                (row['status'], row['checks'], row['steps']),
                ('UNKNOWN', b, []),
            )
            self.assertIn('budget', row['reason'])

    def test_validation(self):
        for b in (0, 513):
            with self.assertRaises(ValueError):
                search_proofs(G, budget=b)
        with self.assertRaises(ValueError):
            search_proofs(G, goal='absent')
        with self.assertRaises(ValueError):
            parse(G.replace('version: 1', compatibility_header(23)))
        with self.assertRaises(ValueError):
            search_proofs(HEADER)

    def test_no_plan_required(self):
        self.assertTrue(
            all(
                r['status'] == 'PROVED'
                for r in search_proofs(G.split('strategies:')[0])
            ),
        )

    def test_horn(self):
        f = ROOT / 'examples' / 'proofs' / 'squares.model'
        self.assertEqual(
            search_proofs(f.read_text(), f)[0]['method'],
            'backward chaining',
        )
        self.assertEqual(
            search_proofs(HEADER + 'prove:\n  - Item is_a A\n')[0]['status'],
            'PROVED',
        )

    def test_normal_prove_and_editor(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertTrue(run(G, prove_only=True))
            self.assertFalse(run(OPEN, prove_only=True))
        self.assertIn('local lemma', buf.getvalue())
        self.assertEqual(
            [r['status'] for r in Doc(D / 'geometry.model', G).proofs()],
            ['PROVED', 'PROVED'],
        )

    def test_database(self):
        with Database(':memory:') as db:
            db.load(OPEN)
            db.load(L)
            self.assertEqual(
                db.search('Logic', at=1)['reports'][0]['status'],
                'UNKNOWN',
            )
            self.assertEqual(db.search('Logic')['reports'][0]['status'], 'PROVED')
            self.assertEqual(
                db.export('Logic', fmt='json')['searches'],
                db.search('Logic')['reports'],
            )
            db.revert('Logic', 1)
            self.assertEqual(
                db.search('Logic')['reports'],
                db.search('Logic', at=1)['reports'],
            )

    def test_cli(self):
        for file, status, exitcode in [('logic', 'PROVED', 0), ('open', 'UNKNOWN', 1)]:
            r = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / 'model.py'),
                    'search',
                    str(D / (file + '.model')),
                    '--goal',
                    'bird_animal',
                    '--json',
                ],
                capture_output=True,
            )
            self.assertEqual(r.returncode, exitcode, r.stderr)
            self.assertEqual(json.loads(r.stdout)[0]['status'], status)
