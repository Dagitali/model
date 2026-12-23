"""Replay, reject corrupted witnesses, and test the supported formal fragment."""

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from modellang_core.certificates import certificate, checked
from modellang_core.kernel import digest, replay
from tests.support.headers import compatibility_header
from tests.test_release import invoke

FILE = 'examples/proofs/squares.model'
SRC = Path(FILE).read_text()


class ProofTests(TestCase):
    def test_script(self):
        self.assertEqual(invoke('prove', FILE)[0], 0)
        for s in [
            SRC.replace('      - qed', ''),
            SRC.replace(
                'apply: square_is_rectangle',
                'apply: rectangle_is_quadrilateral',
            ),
            SRC.replace('      - apply: rectangle_is_quadrilateral', ''),
            SRC.replace('apply: square_is_rectangle', 'apply: absent'),
            SRC.replace('version: 1', compatibility_header(9)),
        ]:
            self.assertEqual(invoke('prove', '-', source=s)[0], 2)

    def test_standalone(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sample.model'
            path.write_text(SRC)
            self.assertEqual(invoke('prove', str(path), '--certificate')[0], 0)
            proof = str(path.with_suffix('.modelproof'))
            self.assertNotIn(b'\r\n', Path(proof).read_bytes())
            command = [sys.executable, '-IS', 'modellang_core/kernel.py', proof]
            self.assertIn('VERIFIED', subprocess.check_output(command, text=True))
            self.assertEqual(invoke('verify', proof, '--against', str(path))[0], 0)
            path.write_text(SRC + '# changed\n')
            self.assertEqual(invoke('verify', proof, '--against', str(path))[0], 2)

    def test_negative_replay(self):
        good = certificate(checked(SRC, None))
        for key, val in [
            (0, 'missing'),
            (1, [1]),
            (1, [-1]),
            (1, [False]),
            (2, ['isa', '?x', 'Shapes.Quadrilateral']),
        ]:
            doc = copy.deepcopy(good)
            doc['payload']['claims'][0]['steps'][0][key] = val
            doc['sha256'] = digest(doc['payload'])
            with self.assertRaises(ValueError):
                replay(doc)
        good['payload']['claims'][0]['steps'].pop()
        with self.assertRaisesRegex(ValueError, 'checksum'):
            replay(good)
        good['sha256'] = digest(good['payload'])
        with self.assertRaisesRegex(ValueError, 'goal'):
            replay(good)

    def test_shared_variable(self):
        src = """ontology: Chain
rules:
  step: ?x link ?y ∧ ?y link ?z ⇒ ?x link ?z
facts:
  - A link B
  - B link C
  - D link E
proofs:
  - A link C"""
        doc = certificate(checked(src, None))
        doc['payload']['claims'][0]['steps'][0][1][1] = 2
        doc['sha256'] = digest(doc['payload'])
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            replay(doc)

    def test_lock(self):
        with TemporaryDirectory() as tmp:
            dep = Path(tmp) / 'lib.model'
            dep.write_text('ontology: Lib\nversion: 1\nclasses:\n  - Square')
            path = Path(tmp) / 'app.model'
            path.write_text(
                'ontology: X\nversion: 1\nimports:\n  g: lib.model\ninstances:\n  S: g.Square',
            )
            self.assertEqual(invoke('compile', str(path))[0], 0)
            self.assertEqual(
                json.loads(path.with_suffix('.modelir').read_text())['version'],
                '1',
            )
            args = (
                'verify',
                str(path.with_suffix('.modellock')),
                '--against',
                str(path),
            )
            self.assertEqual(invoke(*args)[0], 0)
            dep.write_text(dep.read_text() + '\n# changed')
            self.assertEqual(invoke(*args)[0], 2)

    def test_lean(self):
        for f in (FILE, 'examples/interop/geometry.model', 'examples/geometry.model'):
            code, out, err = invoke('export', f, '--format', 'lean')
            self.assertEqual(code, 0, err)
            self.assertIn('exact h', out)
            self.assertNotIn('sorry', out)

    @skipUnless(shutil.which('lean'), 'optional Lean toolchain')
    def test_compile_lean(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Proof.lean'
            for f in (
                FILE,
                'examples/interop/geometry.model',
                'examples/geometry.model',
            ):
                path.write_text(invoke('export', f, '--format', 'lean')[1])
                subprocess.run(
                    ['lean', str(path)],
                    check=True,
                    capture_output=True,
                    timeout=45,
                )

    def test_explain(self):
        self.assertIn('Every square is a rectangle', invoke('explain', FILE)[1])
        self.assertIn(
            'Shapes.Rectangle(?x)',
            invoke('explain', FILE, '--level', 'formal')[1],
        )
        self.assertIn(
            r'\end{document}',
            invoke('explain', FILE, '--format', 'latex')[1],
        )

    def test_limits(self):
        self.assertEqual(
            invoke(
                'export',
                '-',
                '--format',
                'lean',
                source=Path('examples/proofs/strategies.model')
                .read_text()
                .replace('version: 1', compatibility_header(10)),
            )[0],
            2,
        )
        for invalid in ('', 'null', '[]', '{"format":"MODEL-Horn/1"}'):
            self.assertEqual(invoke('verify', '-', source=invalid)[0], 2)

    def test_equivalent_tokens(self):
        src = 'ontology: X\nversion: 1\ntheorems:\n  a: '
        for expr, sym in [
            ('2 divides 6', '2 ∣ 6'),
            ('true equivalent false', 'true ≡ false'),
            ('2 element_of {2}', '2 ∈ {2}'),
            ('{1} subset_of {1,2}', '{1} ⊆ {1,2}'),
            ('{1} intersection {2} = {}', '{1} ∩ {2} = {}'),
        ]:
            a = invoke('ir', '-', source=src + expr)
            self.assertEqual(a[0], 0, a)
            self.assertEqual(a, invoke('ir', '-', source=src + sym))

    def test_methods(self):
        path = 'examples/proofs/strategies.model'
        code, out, err = invoke('prove', path)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count('PROVED theorem'), 7)
        for method in ('cases', 'structural_induction'):
            src = f'ontology: Bad\nversion: 1\ntheorems:\n  bad: ∀ ?x: Natural. ?x = 0\nstrategies:\n  bad: {method}'
            self.assertEqual(invoke('prove', '-', source=src)[0], 1)

    def test_foundations(self):
        code, out, err = invoke('prove', 'examples/proofs/foundations.model')
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count('PROVED theorem'), 15)

    def test_bad_distributions(self):
        src = (
            Path('modellang_core/stdlib/probability.model')
            .read_text()
            .replace('1/6', '1/5')
        )
        self.assertEqual(
            invoke('run', '-', source=src + 'evaluate:\n  p: probability(die,Even)')[0],
            2,
        )
