"""
:mod:`tests.integration.test_i_construct` module.

Test interactive Horn proof construction.

Notes
-----
Check that hints can be replayed and that undo restores the proof state.
"""

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import ProofSession
from modellang_core.certificates import certificate, checked
from modellang_core.construct import command
from modellang_core.kernel import digest, replay

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'
G = D / 'construct/geometry.model'
S = D / 'proofs/squares.model'


# !SECTION


# SECTION: TESTS


class TestConstruction:
    """Exercise interactive Horn proof construction."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Create a temporary workspace for proof sessions.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.out = tmp_path / 'progress.modelsession'

    def run_cli(
        self: Self,
        *args: str | Path,
    ) -> tuple[int, str, str]:
        """
        Run the construction CLI and capture status and both streams.

        Parameters
        ----------
        *args : str or Path
            Operands in the order supplied by the caller.

        Returns
        -------
        tuple
            Exit status, standard output and diagnostics.
        """
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = command(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def test_hint_pure(self: Self) -> None:
        """Keep hints from changing the proof."""
        s = ProofSession(G)
        before = s.context()
        h = s.hint()
        assert h['remaining'] == 3
        assert before == s.context()
        s.apply(h['number'])
        assert s.hint()['remaining'] == 2

    def test_hint_replayed(self: Self) -> None:
        """Verify the steps offered as hints."""
        s = ProofSession(G)
        with patch('modellang_core.certificates.replay', wraps=replay) as checker:
            s.hint()
            assert len(checker.call_args.args[0]['payload']['claims'][0]['steps']) == 3

    def test_manual(self: Self) -> None:
        """Apply proof steps manually."""
        s = ProofSession(S)
        s.apply('square_is_rectangle')
        s.apply('Shapes.rectangle_is_quadrilateral')
        assert s.complete
        assert s.certificate() == certificate(checked(S.read_text(), S))
        assert s.choices() == []
        assert s.hint() is None

    def test_isolation(self: Self) -> None:
        """Isolate the contexts of separate goals."""
        s = ProofSession(G)
        s.apply(1)
        s.focus('both_imply_square')
        assert [r['source'] for r in s.context()] == ['given', 'given']
        assert s.hint()['rows'] == [1, 2]
        s.apply('recognize_square')
        assert not s.complete
        s.focus(1)
        assert len(s.context()) == 2
        with pytest.raises(ValueError):
            s.certificate()

    def test_ambiguous(self: Self) -> None:
        """Require a unique step selection."""
        s = ProofSession(D / 'sets.model')
        with pytest.raises(ValueError, match='use its number'):
            s.apply('membership')
        assert len(s.context()) == 6
        for i in range(1, 4):
            s.focus(i)
            while s.hint():
                s.apply(s.hint()['number'])
        assert len(replay(s.certificate())['claims']) == 3

    def test_invalid(self: Self) -> None:
        """Reject invalid proof steps."""
        s = ProofSession(G)
        for key in (0, 999, 'unknown', 'four_sides'):
            with pytest.raises(ValueError):
                s.apply(key)
        with pytest.raises(ValueError):
            s.focus(0)
        assert len(s.context()) == 1

    def test_undo(self: Self) -> None:
        """Undo an applied step."""
        s = ProofSession(S)
        s.apply(1)
        s.apply(1)
        s.undo()
        assert not s.complete
        assert s.hint()['remaining'] == 1
        s.reset()
        assert len(s.context()) == 1
        with pytest.raises(ValueError):
            s.undo()

    def test_unreachable(self: Self) -> None:
        """Handle unreachable conclusions."""
        p = self.out.with_suffix('.model')
        p.write_text(
            'ontology: Open\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Square\n  - Tile is_a Circle\n',
        )
        s = ProofSession(p)
        assert s.current == 2
        assert s.hint() is None
        assert self.run_cli(p, '--do', 'hint')[0] == 1

    def test_only_horn(self: Self) -> None:
        """Restrict construction to Horn goals."""
        with pytest.raises(ValueError, match='Horn'):
            ProofSession(D / 'search/logic.model')

    def test_resume(self: Self) -> None:
        """Resume a saved session."""
        s = ProofSession(G)
        s.apply('as_rhombus')
        s.focus(2)
        s.apply('recognize_square')
        s.save(self.out)
        r = ProofSession.resume(G, self.out)
        assert s.goals() == r.goals()
        assert s.current == r.current
        assert s.context() == r.context()
        with pytest.raises(FileExistsError):
            s.save(self.out)

    def test_tampered(self: Self) -> None:
        """Reject a modified session."""
        doc = json.loads(G.with_suffix('.modelsession').read_text())
        doc['steps'][0][0][2][-1] = 'Geometry.Quadrilateral'
        self.out.write_text(json.dumps(doc))
        with pytest.raises(ValueError, match='invalid saved'):
            ProofSession.resume(G, self.out)

    def test_source_changed(self: Self) -> None:
        """Detect changes to the original source."""
        p = self.out.with_suffix('.model')
        p.write_text(G.read_text() + '\n# changed\n')
        with pytest.raises(ValueError, match='mismatch'):
            ProofSession.resume(p, G.with_suffix('.modelsession'))

    def test_alternative_proof(self: Self) -> None:
        """Accept an alternative valid derivation."""
        doc = json.loads(G.with_suffix('.modelproof').read_text())
        assert doc != certificate(checked(G.read_text(), G))
        ProofSession(G).verify(doc)

    def test_missing_goal(self: Self) -> None:
        """Handle a missing proof obligation."""
        doc = json.loads(G.with_suffix('.modelproof').read_text())
        doc['payload']['claims'].pop()
        doc['sha256'] = digest(doc['payload'])
        replay(doc)
        with pytest.raises(ValueError, match='source obligations'):
            ProofSession(G).verify(doc)

    def test_forged_proof(self: Self) -> None:
        """Reject forged proof evidence."""
        doc = json.loads(G.with_suffix('.modelproof').read_text())
        doc['payload']['claims'][0]['steps'][0][1] = [1]
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='reference'):
            ProofSession(G).verify(doc)

    def test_repl(self: Self) -> None:
        """Construct a proof in the REPL."""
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
        assert code == 0
        assert 'VERIFIED' in out
        assert 'invalid application' in err

    def test_batch(self: Self) -> None:
        """Compare batch export with the example certificate."""
        args: list[str | Path] = [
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
        assert self.run_cli(*args)[0] == 0
        assert self.out.read_bytes() == G.with_suffix('.modelproof').read_bytes()
        assert self.run_cli(G, '--check', self.out)[0] == 0
        assert self.run_cli(*args)[0] == 2

    def test_no_partial_certificate(self: Self) -> None:
        """Prevent export of incomplete proofs."""
        assert self.run_cli(G, '--do', f'export {self.out}')[0] == 2
        assert not self.out.exists()


# !SECTION
