"""
:mod:`tests.integration.interop.test_i_lean` module.

Test interchange between MODEL and Lean 4.

Notes
-----
Check imported declarations and reject unsupported syntax.
"""

import shutil
import subprocess
from collections.abc import Callable
from typing import ClassVar, Self
from unittest.mock import patch

import pytest

from modellang_core import (
    Database,
    export_lean,
    import_lean,
    lean_roundtrip,
    parse,
    verify_lean,
)
from modellang_core.logic.horn import close
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_output, execute, invoke, invoke_json
from tests.support.examples import InvalidParseSuite
from tests.support.headers import compatibility_header
from tests.support.workspace import WorkspaceSuite

# SECTION: CONSTANTS


requires_lean = pytest.mark.skipif(
    not shutil.which('lean'),
    reason='Lean 4 executable required',
)
LEAN_EXAMPLES = EXAMPLES / 'lean'
ARITHMETIC = (LEAN_EXAMPLES / 'arithmetic.model').read_text(encoding='utf-8')
SHAPES = (LEAN_EXAMPLES / 'shapes.model').read_text(encoding='utf-8')
COUNTING_PATH = LEAN_EXAMPLES / 'counting.lean'
COUNTING = COUNTING_PATH.read_text(encoding='utf-8')
FALSE_CLAIM = (LEAN_EXAMPLES / 'false.model').read_text(encoding='utf-8')


# !SECTION


# SECTION: TESTS


class TestInterchange:
    """Check the translation of declarations between MODEL and Lean."""

    def test_arithmetic(self: Self) -> None:
        """Translate arithmetic declarations."""
        out = export_lean(ARITHMETIC)
        assert 'def twice (n : Nat) : Nat' in out
        assert 'axiom' not in '\n'.join(out.splitlines()[1:])
        assert export_lean(import_lean(out)) == out
        path = LEAN_EXAMPLES / 'arithmetic.model'
        assert cli_output('export', path, '--format', 'lean') == out
        assert 'sorry' not in out

    def test_cli_audit(self: Self) -> None:
        """Decode simulated Lean audit output after a CLI round trip."""
        log = (
            "'Counting.triple_value' does not depend on any axioms\n"
            "'Counting.larger' depends on axioms: [A, B]"
        )
        with patch('modellang_core.interop.lean.subprocess.run') as run:
            run.return_value = subprocess.CompletedProcess([], 0, log, '')
            report = invoke_json(dict, 'lean', 'roundtrip', COUNTING_PATH)
            run.assert_called_once()
        assert report['roundtrip'] is True
        assert report['verified'] == ['triple_value', 'larger']
        assert report['dependencies'] == {
            'Counting.triple_value': [],
            'Counting.larger': ['A', 'B'],
        }

    def test_db(self: Self) -> None:
        """Retain translated declarations in storage."""
        with Database(':memory:') as db:
            db.load(ARITHMETIC)
            exported = db.export('Arithmetic')
            assert isinstance(exported, str)
            assert export_lean(exported) == export_lean(ARITHMETIC)

    def test_evaluate(self: Self) -> None:
        """Evaluate imported expressions."""
        src = ARITHMETIC + 'evaluate:\n  eight: twice(successor(3))\n'
        facts = parse(src)[1]
        assert hasattr(facts, 'schema')
        assert ('eight', '8') in facts.schema['evaluate']

    def test_handwritten(self: Self) -> None:
        """Import handwritten declarations."""
        src = import_lean(COUNTING)
        assert cli_output('lean', 'import', COUNTING_PATH) == src
        assert src == (LEAN_EXAMPLES / 'counting.model').read_text(encoding='utf-8')
        assert execute(src, prove_only=True)[0]

    def test_import_not_trusted(self: Self) -> None:
        """Check imported claims independently."""
        with patch('modellang_core.interop.lean.subprocess.run') as exe:
            source = import_lean('theorem wrong (n : Nat) : n + 1 = n := by rfl')
            exe.assert_not_called()
        assert 'theorems:' in source
        assert 'axioms:' not in source
        assert not execute(source, prove_only=True)[0]

    @pytest.mark.parametrize(
        'declaration',
        [
            'axiom assumption : 0 = 1',
            'def twice (x : Nat) : Nat := x + x',
            'lemma lost : 0 = 1 := by rfl',
            'theorem lost : 0 = 1 := by rfl',
        ],
    )
    def test_indented_declaration(
        self: Self,
        declaration: str,
    ) -> None:
        """
        Reject a declaration that would disappear into discarded proof text.

        Parameters
        ----------
        declaration : str
            Misplaced top-level declaration after a tactic.
        """
        source = f'theorem first : 1 = 1 := by\n  rfl\n  -- comment\n  {declaration}'
        with pytest.raises(ValueError, match='line 4: unexpected indentation'):
            import_lean(source)

    def test_lean_precedence(self: Self) -> None:
        """Preserve Lean operator precedence."""
        from modellang_core.interop.lean import Reader

        reader: Callable[[str, set[str], set[str], list[str]], Reader] = Reader
        read: Callable[[Reader], str] = Reader.read
        functions = {'A', 'B', 'C'}
        valid = reader('A x → B x ↔ C x', functions, set(), ['x'])
        assert read(valid) == '((A(?x) ⇒ B(?x)) ⇔ C(?x))'
        with pytest.raises(ValueError):
            read(reader('A x ↔ B x ↔ C x', functions, set(), ['x']))

    def test_multi_binder(self: Self) -> None:
        """Translate multiple bound variables."""
        src = import_lean('theorem comm (x y : Nat) : x + y = y + x := by omega')
        assert '∀ ?x: Natural.' in src
        assert '∀ ?y: Natural.' in src
        assert execute(src, prove_only=True)[0]

    def test_proof_continuation(self: Self) -> None:
        """Read a continued proof with whitespace between header tokens."""
        source = 'lemma\tidentityClaim (x : Nat) : x = x := by\n  -- note\n  rfl'
        assert 'identityClaim: (∀ ?x: Natural. (?x = ?x))' in import_lean(source)

    def test_reject_lean_input(self: Self) -> None:
        """Require MODEL input for direct export and verification."""
        for action in ('export', 'verify'):
            status, out, error = invoke('lean', action, COUNTING_PATH)
            assert (status, out) == (1, '')
            assert 'expected MODEL source' in error

    def test_reject_missing_audit(self: Self) -> None:
        """Require the expected verification audit."""
        with patch('modellang_core.interop.lean.subprocess.run') as run:
            for text, reason in [
                ('', 'missing Lean axiom audit'),
                ("warning: uses 'sorry'", 'verification failed'),
                (
                    "'Negative.false_successor' depends on axioms: [sorryAx]",
                    'verification failed',
                ),
            ]:
                run.return_value = subprocess.CompletedProcess([], 0, text, '')
                with pytest.raises(ValueError, match=reason):
                    verify_lean(FALSE_CLAIM)

    def test_reject_unavailable_lean(self: Self) -> None:
        """Report a missing Lean installation."""
        with patch('modellang_core.interop.lean.subprocess.run') as run:
            run.side_effect = FileNotFoundError
            with pytest.raises(ValueError, match='not found'):
                verify_lean(ARITHMETIC)
            run.side_effect = subprocess.TimeoutExpired('lean', 30)
            with pytest.raises(ValueError, match='timed out'):
                verify_lean(ARITHMETIC)

    def test_shapes(self: Self) -> None:
        """Translate the geometry example."""
        out = export_lean(SHAPES)
        back = import_lean(out)
        assert 'def Both (x : Entity) : Prop' in out
        assert export_lean(back) == out
        _, f, r, _ = parse(back)
        assert ('isa', 'Shapes.Tile', 'Shapes.Rectangle') in close(f, r)[0]
        assert hasattr(f, 'schema')
        assert {k for k, _, _ in f.schema['formulas']} == {'definition', 'theorem'}

    @pytest.mark.parametrize(
        ('convert', 'source', 'diagnostic'),
        [
            (import_lean, 'theorem test : 1 = 2 := by sorry', 'proof placeholder'),
            (import_lean, 'theorem test : 1 = 2 := by admit', 'proof placeholder'),
            (import_lean, 'theorem test : 1 = 2 := by', 'missing proof body'),
            (import_lean, 'def bad (n : Nat) : Nat := n - 1', 'Lean syntax'),
            (import_lean, 'def bad (n : Real) : Real := n', 'typed binder'),
            (
                import_lean,
                'def bad (n : Int) : Nat := 0',
                'unsupported definition type',
            ),
            (import_lean, 'axiom bad (x x : Nat) : x = x', 'duplicate binder'),
            (import_lean, 'axiom modelFact1 : 1 = 1', 'invalid generated membership'),
            (
                import_lean,
                'axiom modelEdge1 : 1 = 1',
                'invalid generated class inclusion',
            ),
            (
                import_lean,
                '  theorem t : 1 = 1 := by rfl',
                'line 1: unexpected indentation',
            ),
            (
                import_lean,
                'lemma t : 1 = 1 := by\n  sorry',
                'line 2: proof placeholder',
            ),
            (
                export_lean,
                'ontology: Bare\nclasses:\n  - A',
                'linked first-order ontology',
            ),
            (import_lean, 'namespace Foo\n' + COUNTING, 'one namespace'),
            (import_lean, '#eval 3+4', 'expected an axiom'),
            (import_lean, 'axiom X : Entity → Prop', 'declare Entity first'),
            (import_lean, 'import Mathlib\n' + COUNTING, 'expected an axiom'),
            (import_lean, 'def a (n : Nat) : Nat := m', 'unsupported Lean expression'),
            (
                export_lean,
                ARITHMETIC + 'evaluate:\n  value: twice(2)\n',
                'section evaluate',
            ),
            (export_lean, FALSE_CLAIM.replace('Natural', 'Real'), 'Natural or Integer'),
            (export_lean, FALSE_CLAIM.replace('?n + 1', '?n - 1'), 'Lean operator'),
            (
                export_lean,
                ARITHMETIC.replace('version: 1', compatibility_header(24)),
                'unknown section',
            ),
            (export_lean, SHAPES.replace('Tile', 'x'), 'binder shadows'),
            (export_lean, SHAPES.replace('Square', 'sorry'), 'reserved Lean name'),
        ],
    )
    def test_unsupported_translation(
        self: Self,
        convert: Callable[[str], str],
        source: str,
        diagnostic: str,
    ) -> None:
        """
        Reject unsupported Lean syntax and MODEL constructs.

        Parameters
        ----------
        convert : Callable
            Import Lean or export MODEL declarations.
        source, diagnostic : str
            Invalid input and the expected reason for rejection.
        """
        with pytest.raises(ValueError, match=diagnostic):
            convert(source)


class TestLeanExport(WorkspaceSuite):
    """Isolate Lean files created by the export command."""

    def test_output_protection(self: Self) -> None:
        """Protect existing output files in an isolated export directory."""
        output = self.root / 'out.lean'
        args = ('lean', 'export', LEAN_EXAMPLES / 'shapes.model', '-o', output)
        assert cli_output(*args) == ''
        assert output.read_text(encoding='utf-8') == export_lean(SHAPES)
        output.write_text('existing work', encoding='utf-8')
        code, _, error = invoke(*args)
        assert code == 1
        assert output.name in error
        assert output.read_text(encoding='utf-8') == 'existing work'


class TestPortableProofs(WorkspaceSuite):
    """Inspect and compile the same generated proof for each example."""

    evidence: ClassVar[str]

    # SECTION: FIXTURES

    @pytest.fixture(
        scope='class',
        autouse=True,
        params=['proofs/squares.model', 'interop/geometry.model', 'geometry.model'],
    )
    @classmethod
    def export_proof(
        cls: type[Self],
        request: pytest.FixtureRequest,
    ) -> None:
        """
        Export each portable proof once for inspection and compilation.

        Parameters
        ----------
        request : pytest.FixtureRequest
            Source example selected by pytest.
        """
        path = EXAMPLES / request.param
        cls.evidence = cli_output('export', path, '--format', 'lean')

    # !SECTION

    # SECTION: TESTS

    @requires_lean
    def test_compile_lean(self: Self) -> None:
        """Compile the generated Lean proof in an isolated directory."""
        path = self.root / 'Proof.lean'
        path.write_text(self.evidence, encoding='utf-8')
        subprocess.run(['lean', path], check=True, capture_output=True, timeout=45)

    def test_evidence(self: Self) -> None:
        """Inspect generated Lean evidence for unfinished proofs."""
        assert 'exact h' in self.evidence
        assert 'sorry' not in self.evidence

    # !SECTION


@requires_lean
class TestLeanKernel:
    """Check generated proofs with an installed Lean executable."""

    def test_negative(self: Self) -> None:
        """Reject invalid proof evidence."""
        with pytest.raises(ValueError, match='Lean verification failed'):
            verify_lean(FALSE_CLAIM)

    def test_original_and_regenerated(self: Self) -> None:
        """Compare original and regenerated proofs."""
        subprocess.run(
            ['lean', str(COUNTING_PATH)],
            check=True,
            capture_output=True,
            timeout=30,
        )
        assert lean_roundtrip(import_lean(COUNTING))['verified'] == [
            'triple_value',
            'larger',
        ]

    def test_prove_arithmetic(self: Self) -> None:
        """Check the arithmetic proof with Lean."""
        report = lean_roundtrip(ARITHMETIC)
        assert len(checked_field(report, 'verified', list)) == 3
        assert all(
            not a.startswith('Arithmetic.')
            for deps in checked_field(report, 'dependencies', dict).values()
            for a in deps
        )

    def test_prove_geometry(self: Self) -> None:
        """Check the geometry proof with Lean."""
        report = lean_roundtrip(SHAPES)
        dependencies = checked_field(report, 'dependencies', dict)
        assert 'Shapes.modelFact1' in dependencies['Shapes.example_tile']
        assert 'Shapes.modelFact1' not in dependencies['Shapes.inclusion']

    def test_reverse_roundtrip(self: Self) -> None:
        """Round-trip from Lean through MODEL."""
        assert lean_roundtrip(COUNTING, COUNTING_PATH)['roundtrip']

    def test_search_compatibility(self: Self) -> None:
        """Use proof search on translated input."""
        path = EXAMPLES / 'search/logic.model'
        report = lean_roundtrip(path.read_text(encoding='utf-8'))
        assert len(checked_field(report, 'verified', list)) == 3


@InvalidParseSuite.cases(
    [
        *[
            ('?n + ?n', expr, 'expected polynomial in a natural variable')
            for expr in ('?n - 1', '?n / 2', '2.5', '?n ^ ?n')
        ],
        ('?n + ?n', '?x', 'free variable ?x'),
        ('?n + ?n', 'twice(?n)', 'expected math, found undeclared name'),
        *[
            ('twice(?n) =', f'{call} =', 'expected one natural number expression')
            for call in ('twice(-1)', 'twice(1,2)', 'twice(?n - 1)', 'twice(0.1)')
        ],
    ],
)
class TestInvalidArithmetic(InvalidParseSuite):
    """Reject malformed function declarations and calls."""

    example = ARITHMETIC, LEAN_EXAMPLES / 'arithmetic.model'


# !SECTION
