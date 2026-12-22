import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from modellang_core import ProofSession
from modellang_core.certificates import certificate, checked
from modellang_core.construct import command
from modellang_core.kernel import digest, replay

D = Path(__file__).resolve().parents[1] / 'examples'
G = D / 'construct/geometry.model'
S = D / 'proofs/squares.model'


class Construction(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / 'progress.modelsession'

    def run_cli(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = command(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def test_hint_pure(self):
        s = ProofSession(G)
        before = s.context()
        h = s.hint()
        self.assertEqual(h['remaining'], 3)
        self.assertEqual(before, s.context())
        s.apply(h['number'])
        self.assertEqual(s.hint()['remaining'], 2)

    def test_hint_replayed(self):
        s = ProofSession(G)
        with patch('modellang_core.certificates.replay', wraps=replay) as checker:
            s.hint()
            self.assertEqual(
                len(checker.call_args.args[0]['payload']['claims'][0]['steps']),
                3,
            )

    def test_manual(self):
        s = ProofSession(S)
        s.apply('square_is_rectangle')
        s.apply('Shapes.rectangle_is_quadrilateral')
        self.assertTrue(s.complete)
        self.assertEqual(s.certificate(), certificate(checked(S.read_text(), S)))
        self.assertEqual(s.choices(), [])
        self.assertIsNone(s.hint())

    def test_isolation(self):
        s = ProofSession(G)
        s.apply(1)
        s.focus('both_imply_square')
        self.assertEqual([r['source'] for r in s.context()], ['given', 'given'])
        self.assertEqual(s.hint()['rows'], [1, 2])
        s.apply('recognize_square')
        self.assertFalse(s.complete)
        s.focus(1)
        self.assertEqual(len(s.context()), 2)
        with self.assertRaises(ValueError):
            s.certificate()

    def test_ambiguous(self):
        s = ProofSession(D / 'sets.model')
        with self.assertRaisesRegex(ValueError, 'use its number'):
            s.apply('membership')
        self.assertEqual(len(s.context()), 6)
        for i in range(1, 4):
            s.focus(i)
            while s.hint():
                s.apply(s.hint()['number'])
        self.assertEqual(len(replay(s.certificate())['claims']), 3)

    def test_invalid(self):
        s = ProofSession(G)
        for key in (0, 999, 'unknown', 'four_sides'):
            with self.assertRaises(ValueError):
                s.apply(key)
        with self.assertRaises(ValueError):
            s.focus(0)
        self.assertEqual(len(s.context()), 1)

    def test_undo(self):
        s = ProofSession(S)
        s.apply(1)
        s.apply(1)
        s.undo()
        self.assertFalse(s.complete)
        self.assertEqual(s.hint()['remaining'], 1)
        s.reset()
        self.assertEqual(len(s.context()), 1)
        with self.assertRaises(ValueError):
            s.undo()

    def test_unreachable(self):
        p = self.out.with_suffix('.model')
        p.write_text(
            'ontology: Open\nversion: 0.2\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Square\n  - Tile is_a Circle\n',
        )
        s = ProofSession(p)
        self.assertEqual(s.current, 2)
        self.assertIsNone(s.hint())
        self.assertEqual(self.run_cli(p, '--do', 'hint')[0], 1)

    def test_only_horn(self):
        with self.assertRaisesRegex(ValueError, 'Horn'):
            ProofSession(D / 'search/logic.model')

    def test_resume(self):
        s = ProofSession(G)
        s.apply('as_rhombus')
        s.focus(2)
        s.apply('recognize_square')
        s.save(self.out)
        r = ProofSession.resume(G, self.out)
        self.assertEqual(s.goals(), r.goals())
        self.assertEqual(s.current, r.current)
        self.assertEqual(s.context(), r.context())
        with self.assertRaises(FileExistsError):
            s.save(self.out)

    def test_tampered(self):
        doc = json.loads(G.with_suffix('.modelsession').read_text())
        doc['steps'][0][0][2][-1] = 'Geometry.Quadrilateral'
        self.out.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, 'invalid saved'):
            ProofSession.resume(G, self.out)

    def test_source_changed(self):
        p = self.out.with_suffix('.model')
        p.write_text(G.read_text() + '\n# changed\n')
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            ProofSession.resume(p, G.with_suffix('.modelsession'))

    def test_alternative_proof(self):
        doc = json.loads(G.with_suffix('.modelproof').read_text())
        self.assertNotEqual(doc, certificate(checked(G.read_text(), G)))
        ProofSession(G).verify(doc)

    def test_missing_goal(self):
        doc = json.loads(G.with_suffix('.modelproof').read_text())
        doc['payload']['claims'].pop()
        doc['sha256'] = digest(doc['payload'])
        replay(doc)
        with self.assertRaisesRegex(ValueError, 'source obligations'):
            ProofSession(G).verify(doc)

    def test_forged_proof(self):
        doc = json.loads(G.with_suffix('.modelproof').read_text())
        doc['payload']['claims'][0]['steps'][0][1] = [1]
        doc['sha256'] = digest(doc['payload'])
        with self.assertRaisesRegex(ValueError, 'reference'):
            ProofSession(G).verify(doc)

    def test_repl(self):
        with patch(
            'builtins.input',
            side_effect=[
                'help',
                'context',
                'choices',
                'apply 0',
                'next',
                'next',
                'quit',
            ],
        ):
            code, out, err = self.run_cli(S)
        self.assertEqual(code, 0)
        self.assertIn('VERIFIED', out)
        self.assertIn('invalid application', err)

    def test_batch(self):
        args = [
            G,
            '--resume',
            G.with_suffix('.modelsession'),
            '--do',
            'next',
            '--do',
            'next',
            '--do',
            'focus 2',
            '--do',
            'next',
            '--do',
            f'export {self.out}',
        ]
        self.assertEqual(self.run_cli(*args)[0], 0)
        self.assertEqual(
            self.out.read_bytes(),
            G.with_suffix('.modelproof').read_bytes(),
        )
        self.assertEqual(self.run_cli(G, '--check', self.out)[0], 0)
        self.assertEqual(self.run_cli(*args)[0], 2)

    def test_no_partial_certificate(self):
        self.assertEqual(self.run_cli(G, '--do', f'export {self.out}')[0], 2)
        self.assertFalse(self.out.exists())
