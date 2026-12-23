import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core.analogy import (
    command,
    read_plan,
    suggest_analogies,
    transfer_analogy,
    verify_analogy,
)
from modellang_core.database import Database
from tests.support.headers import compatibility_header

D = Path(__file__).resolve().parents[1] / 'examples/analogy'
A, B, P = D / 'ecology.model', D / 'education.model', D / 'transfer.model'
M = dict(
    Habitat='School',
    Meadow='Academy',
    Oak='Ada',
    Organism='Person',
    Plant='Student',
    Tree='Graduate',
    grows_in='studies_at',
)


class AnalogyTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, text):
        path = self.root / (name + '.model')
        path.write_text(text)
        return path

    def pair(self, src='', dst=''):
        header = 'ontology: Shared\nversion: 1\nclasses:\n  A\n  B\n'
        return self.write('left', header + src), self.write('right', header + dst)

    def test_best(self):
        result = suggest_analogies(A, B)
        self.assertEqual(result['best_ties'], 1)
        best = result['candidates'][0]
        self.assertEqual(best['map'], M)
        self.assertEqual((best['matched'], best['features']), (6, 6))

    def test_pin(self):
        for item in suggest_analogies(A, B, pins={'Plant': 'Person'})['candidates']:
            self.assertEqual(item['map']['Plant'], 'Person')

    def test_bad_mapping(self):
        for changes in (
            {'Tree': 'School'},
            {'Tree': 'Ada'},
            {'Tree': 'Missing'},
            {'X': 'School'},
        ):
            with self.assertRaises(ValueError):
                verify_analogy(A, B, M | changes)
        with self.assertRaises(ValueError):
            verify_analogy(A, B, {})

    def test_same_file(self):
        with self.assertRaises(ValueError):
            suggest_analogies(A, A)

    def test_ties(self):
        a, b = self.pair()
        self.assertEqual(suggest_analogies(a, b, limit=1)['best_ties'], 2)
        out = self.root / 'plan.model'
        args = ['suggest', str(a), str(b), '-o', str(out)]
        with redirect_stderr(io.StringIO()):
            self.assertEqual(command(args), 2)
            self.assertFalse(out.exists())
            self.assertEqual(command(args + ['--rank', '2']), 0)
            self.assertEqual(command(args + ['--rank', '1']), 2)
        self.assertEqual(read_plan(out)[0]['status'], 'VERIFIED')
        with self.assertRaises(ValueError):
            transfer_analogy(out)

    def test_verify(self):
        r, _ = read_plan(P)
        self.assertEqual(r['status'], 'VERIFIED')
        self.assertEqual([t['status'] for t in r['transfers']], ['TRANSFERRED'] * 2)

    def test_subset(self):
        r = verify_analogy(A, B, M, theorems=['rooted'])
        self.assertEqual([t['name'] for t in r['transfers']], ['rooted'])

    def test_bad_selection(self):
        for names in [['missing'], ['rooted', 'rooted']]:
            with self.assertRaises(ValueError):
                verify_analogy(A, B, M, theorems=names)

    def test_overlay(self):
        self.assertEqual(transfer_analogy(P), (D / 'translated.model').read_text())

    def test_missing(self):
        r, _ = read_plan(D / 'partial.model')
        self.assertEqual(r['mapping_status'], 'UNVERIFIED')
        self.assertEqual(
            [t['target_check']['status'] for t in r['transfers']],
            ['UNKNOWN'] * 2,
        )
        with self.assertRaises(ValueError):
            transfer_analogy(D / 'partial.model')

    def test_signature(self):
        b = self.write(
            'broader',
            B.read_text().replace('domain: Student', 'domain: Person'),
        )
        r = verify_analogy(A, b, M, theorems=['living_tree'])
        self.assertEqual(r['transfers'][0]['target_check']['status'], 'PROVED')
        self.assertEqual(r['status'], 'BLOCKED')

    def test_indirect(self):
        b = self.write(
            'chain',
            B.read_text().replace(
                '    Student:\n      Graduate',
                '    Trainee:\n      Student:\n        Graduate',
            ),
        )
        self.assertEqual(verify_analogy(A, b, M)['status'], 'VERIFIED')

    def test_direction(self):
        self.assertEqual(
            verify_analogy(A, B, M | dict(Oak='Academy', Meadow='Ada'))['status'],
            'BLOCKED',
        )

    def test_no_leakage(self):
        goal = 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n'
        ax = 'axioms:\n  inclusion: ∀ ?x. A(?x) ⇒ B(?x)\n'
        a, b = self.pair(ax + goal, goal)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        self.assertEqual(r['transfers'][0]['target_check']['status'], 'UNKNOWN')
        self.assertEqual(r['mapping_status'], 'UNVERIFIED')
        a, b = self.pair(goal, ax)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        self.assertEqual(r['mapping_status'], 'VERIFIED')
        self.assertEqual(r['status'], 'BLOCKED')

    def test_vacuity(self):
        ax = 'axioms:\n  empty: ∀ ?x. ¬A(?x)\n'
        a, b = self.pair(ax + 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n', ax)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        self.assertEqual(r['transfers'][0]['target_check']['antecedent'], 'impossible')
        self.assertEqual(r['status'], 'BLOCKED')

    def test_contradiction(self):
        b = self.write('bad', B.read_text() + 'axioms:\n  deny: ¬Student(Ada)\n')
        with self.assertRaises(ValueError):
            verify_analogy(A, b, M)

    def test_escape(self):
        (self.root / A.name).symlink_to(A)
        with self.assertRaises(ValueError):
            read_plan(self.write('plan', P.read_text()))

    def test_gate(self):
        with self.assertRaises(ValueError):
            read_plan(
                self.write(
                    'plan',
                    P.read_text().replace('version: 1', compatibility_header(26)),
                ),
            )

    def test_history(self):
        with Database(':memory:') as db:
            for p in [D / 'partial.model', P]:
                db.load(p.read_text(), p)
            self.assertEqual(db.analogy('EcologyEducation', at=1)['status'], 'BLOCKED')
            self.assertEqual(db.analogy('EcologyEducation')['status'], 'VERIFIED')

    def test_attribute(self):
        sig = 'attributes:\n  size:\n    domain: A\n    range: PositiveInteger\n'
        a, b = self.pair(sig, sig.replace('PositiveInteger', 'Boolean'))
        with self.assertRaisesRegex(ValueError, 'incompatible attribute types'):
            verify_analogy(a, b, dict(A='A', B='B', size='size'))

    def test_rule(self):
        rule = 'rules:\n  inclusion: ?x is_a A ⇒ ?x is_a B\n'
        a, b = self.pair(rule, rule.replace('?x', '?y'))
        self.assertEqual(verify_analogy(a, b, dict(A='A', B='B'))['status'], 'VERIFIED')
        a, b = self.pair(rule)
        self.assertEqual(verify_analogy(a, b, dict(A='A', B='B'))['status'], 'BLOCKED')

    def test_definition(self):
        definition = 'definitions:\n  Both(?x): A(?x) ∧ B(?x)\n'
        a, b = self.pair(definition, definition.replace('∧', '∨'))
        self.assertEqual(
            verify_analogy(a, b, dict(A='A', B='B', Both='Both'))['status'],
            'BLOCKED',
        )
