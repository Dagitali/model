"""
:mod:`tests.test_lean` module.

Test interchange between MODEL and Lean 4.

Notes
-----
Check imported declarations and reject unsupported syntax.
"""

import contextlib
import io
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from modellang_core import (
    Database,
    export_lean,
    import_lean,
    lean_roundtrip,
    parse,
    run,
    verify_lean,
)
from modellang_core.lean import command
from modellang_core.logic import close
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples' / 'lean'
A = (D / 'arithmetic.model').read_text()
G = (D / 'shapes.model').read_text()
C = (D / 'counting.lean').read_text()
F = (D / 'false.model').read_text()


# !SECTION


# SECTION: TESTS


class Interchange(unittest.TestCase):
    """Check the translation of declarations between MODEL and Lean."""

    def test_arithmetic(self):
        """Translate arithmetic declarations."""
        out = export_lean(A)
        self.assertIn('def twice (n : Nat) : Nat', out)
        self.assertNotIn('axiom', '\n'.join(out.splitlines()[1:]))
        self.assertEqual(export_lean(import_lean(out)), out)
        self.assertNotIn('sorry', out)

    def test_shapes(self):
        """Translate the geometry example."""
        out = export_lean(G)
        back = import_lean(out)
        self.assertIn('def Both (x : Entity) : Prop', out)
        self.assertEqual(export_lean(back), out)
        _, f, r, _ = parse(back)
        self.assertIn(('isa', 'Shapes.Tile', 'Shapes.Rectangle'), close(f, r)[0])
        self.assertEqual(
            {k for k, _, _ in f.schema['formulas']},
            {'definition', 'theorem'},
        )

    def test_handwritten(self):
        """Import handwritten declarations."""
        src = import_lean(C)
        self.assertEqual(src, (D / 'counting.model').read_text())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(run(src, prove_only=True))

    def test_multi_binder(self):
        """Translate multiple bound variables."""
        src = import_lean('theorem comm (x y : Nat) : x + y = y + x := by omega')
        self.assertIn('∀ ?x: Natural.', src)
        self.assertIn('∀ ?y: Natural.', src)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(run(src, prove_only=True))

    def test_import_not_trusted(self):
        """Check imported claims independently."""
        with patch('modellang_core.lean.subprocess.run') as exe:
            source = import_lean('theorem wrong (n : Nat) : n + 1 = n := by rfl')
            exe.assert_not_called()
        self.assertIn('theorems:', source)
        self.assertNotIn('axioms:', source)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(run(source, prove_only=True))

    def test_unsupported_lean(self):
        """Reject unsupported Lean syntax."""
        for s in (
            'theorem test : 1 = 2 := by sorry',
            'theorem test : 1 = 2 := by admit',
            'theorem test : 1 = 2 := by',
            'def bad (n : Nat) : Nat := n - 1',
            'def bad (n : Real) : Real := n',
            'namespace Foo\n' + C,
            '#eval 3+4',
            'axiom X : Entity → Prop',
            'import Mathlib\n' + C,
            'def a (n : Nat) : Nat := m',
        ):
            with self.subTest(s=s), self.assertRaises(ValueError):
                import_lean(s)

    def test_unsupported_model(self):
        """Reject unsupported MODEL constructs."""
        for s in (
            A + 'evaluate:\n  value: twice(2)\n',
            F.replace('Natural', 'Real'),
            F.replace('?n + 1', '?n - 1'),
            A.replace('version: 1', compatibility_header(24)),
            G.replace('Tile', 'x'),
            G.replace('Square', 'sorry'),
        ):
            with self.subTest(s=s), self.assertRaises(ValueError):
                export_lean(s)

    def test_reject_function_errors(self):
        """Reject malformed function declarations."""
        for bad in ('?n - 1', '?n / 2', '2.5', '?x', '?n ^ ?n', 'twice(?n)'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(A.replace('?n + ?n', bad))
        for bad in ('twice(-1)', 'twice(1,2)', 'twice(?n - 1)', 'twice(0.1)'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(A.replace('twice(?n) =', bad + ' ='))

    def test_evaluate(self):
        """Evaluate imported expressions."""
        src = A + 'evaluate:\n  eight: twice(successor(3))\n'
        self.assertIn(('eight', '8'), parse(src)[1].schema['evaluate'])

    def test_db(self):
        """Retain translated declarations in storage."""
        with Database(':memory:') as db:
            db.load(A)
            self.assertEqual(export_lean(db.export('Arithmetic')), export_lean(A))

    def test_lean_precedence(self):
        """Preserve Lean operator precedence."""
        from modellang_core.lean import Reader

        self.assertEqual(
            Reader('A x → B x ↔ C x', {'A', 'B', 'C'}, set(), ['x']).read(),
            '((A(?x) ⇒ B(?x)) ⇔ C(?x))',
        )
        with self.assertRaises(ValueError):
            Reader('A x ↔ B x ↔ C x', {'A', 'B', 'C'}, set(), ['x']).read()

    def test_reject_unavailable_lean(self):
        """Report a missing Lean installation."""
        with patch('modellang_core.lean.subprocess.run', side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError, 'not found'):
                verify_lean(A)
        with patch(
            'modellang_core.lean.subprocess.run',
            side_effect=subprocess.TimeoutExpired('lean', 30),
        ):
            with self.assertRaisesRegex(ValueError, 'timed out'):
                verify_lean(A)

    def test_reject_missing_audit(self):
        """Require the expected verification audit."""
        for text in (
            '',
            "warning: uses 'sorry'",
            "'Negative.false_successor' depends on axioms: [sorryAx]",
        ):
            with (
                patch(
                    'modellang_core.lean.subprocess.run',
                    return_value=subprocess.CompletedProcess([], 0, text, ''),
                ),
                self.assertRaises(ValueError),
            ):
                verify_lean(F)

    def test_output_protection(self):
        """Protect existing output files."""
        with TemporaryDirectory() as dest:
            file = Path(dest) / 'out.lean'
            args = ['export', str(D / 'shapes.model'), '-o', str(file)]
            self.assertEqual(command(args), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(command(args), 1)
            self.assertEqual(file.read_text(), export_lean(G))


@unittest.skipUnless(shutil.which('lean'), 'Lean 4 executable required')
class LeanKernel(unittest.TestCase):
    """Check generated proofs with an installed Lean executable."""

    def test_prove_arithmetic(self):
        """Check the arithmetic proof with Lean."""
        report = lean_roundtrip(A)
        self.assertEqual(len(report['verified']), 3)
        self.assertTrue(
            all(
                not a.startswith('Arithmetic.')
                for deps in report['dependencies'].values()
                for a in deps
            ),
        )

    def test_prove_geometry(self):
        """Check the geometry proof with Lean."""
        report = lean_roundtrip(G)
        self.assertIn(
            'Shapes.modelFact1',
            report['dependencies']['Shapes.example_tile'],
        )
        self.assertNotIn(
            'Shapes.modelFact1',
            report['dependencies']['Shapes.inclusion'],
        )

    def test_negative(self):
        """Reject invalid proof evidence."""
        with self.assertRaisesRegex(ValueError, 'Lean verification failed'):
            verify_lean(F)

    def test_reverse_roundtrip(self):
        """Round-trip from Lean through MODEL."""
        self.assertTrue(lean_roundtrip(C, D / 'counting.lean')['roundtrip'])

    def test_original_and_regenerated(self):
        """Compare original and regenerated proofs."""
        subprocess.run(
            ['lean', str(D / 'counting.lean')],
            check=True,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(
            lean_roundtrip(import_lean(C))['verified'],
            ['triple_value', 'larger'],
        )

    def test_search_compatibility(self):
        """Use proof search on translated input."""
        self.assertEqual(
            len(
                lean_roundtrip((D.parent / 'search' / 'logic.model').read_text())[
                    'verified'
                ],
            ),
            3,
        )


# !SECTION
