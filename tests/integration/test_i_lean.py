"""
:mod:`tests.integration.test_i_lean` module.

Test interchange between MODEL and Lean 4.

Notes
-----
Check imported declarations and reject unsupported syntax.
"""

import contextlib
import io
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self
from unittest.mock import patch

import pytest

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


D = Path(__file__).resolve().parents[2] / 'examples' / 'lean'
A = (D / 'arithmetic.model').read_text()
G = (D / 'shapes.model').read_text()
C = (D / 'counting.lean').read_text()
F = (D / 'false.model').read_text()


# !SECTION


# SECTION: TESTS


class TestInterchange:
    """Check the translation of declarations between MODEL and Lean."""

    def test_arithmetic(self: Self) -> None:
        """Translate arithmetic declarations."""
        out = export_lean(A)
        assert 'def twice (n : Nat) : Nat' in out
        assert 'axiom' not in '\n'.join(out.splitlines()[1:])
        assert export_lean(import_lean(out)) == (out)
        assert 'sorry' not in out

    def test_shapes(self: Self) -> None:
        """Translate the geometry example."""
        out = export_lean(G)
        back = import_lean(out)
        assert 'def Both (x : Entity) : Prop' in out
        assert export_lean(back) == out
        _, f, r, _ = parse(back)
        assert ('isa', 'Shapes.Tile', 'Shapes.Rectangle') in close(f, r)[0]
        assert {k for k, _, _ in f.schema['formulas']} == {'definition', 'theorem'}

    def test_handwritten(self: Self) -> None:
        """Import handwritten declarations."""
        src = import_lean(C)
        assert src == (D / 'counting.model').read_text()
        with contextlib.redirect_stdout(io.StringIO()):
            assert run(src, prove_only=True)

    def test_multi_binder(self: Self) -> None:
        """Translate multiple bound variables."""
        src = import_lean('theorem comm (x y : Nat) : x + y = y + x := by omega')
        assert '∀ ?x: Natural.' in src
        assert '∀ ?y: Natural.' in src
        with contextlib.redirect_stdout(io.StringIO()):
            assert run(src, prove_only=True)

    def test_import_not_trusted(self: Self) -> None:
        """Check imported claims independently."""
        with patch('modellang_core.lean.subprocess.run') as exe:
            source = import_lean('theorem wrong (n : Nat) : n + 1 = n := by rfl')
            exe.assert_not_called()
        assert 'theorems:' in source
        assert 'axioms:' not in source
        with contextlib.redirect_stdout(io.StringIO()):
            assert not run(source, prove_only=True)

    @pytest.mark.parametrize(
        's',
        (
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
        ),
    )
    def test_unsupported_lean(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject unsupported Lean syntax.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            import_lean(s)

    @pytest.mark.parametrize(
        's',
        (
            A + 'evaluate:\n  value: twice(2)\n',
            F.replace('Natural', 'Real'),
            F.replace('?n + 1', '?n - 1'),
            A.replace('version: 1', compatibility_header(24)),
            G.replace('Tile', 'x'),
            G.replace('Square', 'sorry'),
        ),
    )
    def test_unsupported_model(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject unsupported MODEL constructs.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            export_lean(s)

    def test_reject_function_errors(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject malformed function declarations.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for bad in ('?n - 1', '?n / 2', '2.5', '?x', '?n ^ ?n', 'twice(?n)'):
            with subtests.test(bad=bad), pytest.raises(ValueError):
                parse(A.replace('?n + ?n', bad))
        for bad in ('twice(-1)', 'twice(1,2)', 'twice(?n - 1)', 'twice(0.1)'):
            with subtests.test(bad=bad), pytest.raises(ValueError):
                parse(A.replace('twice(?n) =', bad + ' ='))

    def test_evaluate(self: Self) -> None:
        """Evaluate imported expressions."""
        src = A + 'evaluate:\n  eight: twice(successor(3))\n'
        assert ('eight', '8') in parse(src)[1].schema['evaluate']

    def test_db(self: Self) -> None:
        """Retain translated declarations in storage."""
        with Database(':memory:') as db:
            db.load(A)
            assert export_lean(db.export('Arithmetic')) == export_lean(A)

    def test_lean_precedence(self: Self) -> None:
        """Preserve Lean operator precedence."""
        from modellang_core.lean import Reader

        assert (
            Reader('A x → B x ↔ C x', {'A', 'B', 'C'}, set(), ['x']).read()
            == '((A(?x) ⇒ B(?x)) ⇔ C(?x))'
        )
        with pytest.raises(ValueError):
            Reader('A x ↔ B x ↔ C x', {'A', 'B', 'C'}, set(), ['x']).read()

    def test_reject_unavailable_lean(self: Self) -> None:
        """Report a missing Lean installation."""
        with patch('modellang_core.lean.subprocess.run', side_effect=FileNotFoundError):
            with pytest.raises(ValueError, match='not found'):
                verify_lean(A)
        with patch(
            'modellang_core.lean.subprocess.run',
            side_effect=subprocess.TimeoutExpired('lean', 30),
        ):
            with pytest.raises(ValueError, match='timed out'):
                verify_lean(A)

    def test_reject_missing_audit(self: Self) -> None:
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
                pytest.raises(ValueError),
            ):
                verify_lean(F)

    def test_output_protection(self: Self) -> None:
        """Protect existing output files."""
        with TemporaryDirectory() as dest:
            file = Path(dest) / 'out.lean'
            args = ['export', str(D / 'shapes.model'), '-o', str(file)]
            assert command(args) == 0
            with contextlib.redirect_stderr(io.StringIO()):
                assert command(args) == 1
            assert file.read_text() == export_lean(G)


@pytest.mark.skipif(not shutil.which('lean'), reason='Lean 4 executable required')
class TestLeanKernel:
    """Check generated proofs with an installed Lean executable."""

    def test_prove_arithmetic(self: Self) -> None:
        """Check the arithmetic proof with Lean."""
        report = lean_roundtrip(A)
        assert len(report['verified']) == 3
        assert all(
            not a.startswith('Arithmetic.')
            for deps in report['dependencies'].values()
            for a in deps
        )

    def test_prove_geometry(self: Self) -> None:
        """Check the geometry proof with Lean."""
        report = lean_roundtrip(G)
        assert 'Shapes.modelFact1' in report['dependencies']['Shapes.example_tile']
        assert 'Shapes.modelFact1' not in report['dependencies']['Shapes.inclusion']

    def test_negative(self: Self) -> None:
        """Reject invalid proof evidence."""
        with pytest.raises(ValueError, match='Lean verification failed'):
            verify_lean(F)

    def test_reverse_roundtrip(self: Self) -> None:
        """Round-trip from Lean through MODEL."""
        assert lean_roundtrip(C, D / 'counting.lean')['roundtrip']

    def test_original_and_regenerated(self: Self) -> None:
        """Compare original and regenerated proofs."""
        subprocess.run(
            ['lean', str(D / 'counting.lean')],
            check=True,
            capture_output=True,
            timeout=30,
        )
        assert lean_roundtrip(import_lean(C))['verified'] == ['triple_value', 'larger']

    def test_search_compatibility(self: Self) -> None:
        """Use proof search on translated input."""
        assert (
            len(
                lean_roundtrip((D.parent / 'search' / 'logic.model').read_text())[
                    'verified'
                ],
            )
            == 3
        )


# !SECTION
