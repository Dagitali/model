"""
:mod:`tests.integration.interactive.test_i_construct` module.

Test interactive Horn proof construction.

Notes
-----
Check that hints can be replayed and that undo restores the proof state.
"""

import json
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import ProofSession
from modellang_core.kernel import digest, replay
from modellang_core.language.loading import BUFFERS
from modellang_core.language.validation import checked
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output, invoke
from tests.support.examples import certificate
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


GEOMETRY = EXAMPLES / 'construct/geometry.model'
SQUARES = EXAMPLES / 'proofs/squares.model'
SESSION = GEOMETRY.with_suffix('.modelsession')
PROOF = GEOMETRY.with_suffix('.modelproof')


# !SECTION


# SECTION: TESTS


class TestConstruction:
    """Exercise interactive Horn proof construction."""

    def test_alternative_proof(self: Self) -> None:
        """Accept an alternative valid derivation."""
        doc = json.loads(PROOF.read_bytes())
        program = checked(GEOMETRY.read_text(encoding='utf-8'), GEOMETRY)
        assert doc != certificate(program)
        ProofSession(GEOMETRY).verify(doc)
        assert 'certificate does not match source' in cli_error(
            'verify',
            PROOF,
            '--against',
            GEOMETRY,
        )

    def test_ambiguous(self: Self) -> None:
        """Require a unique step selection."""
        session = ProofSession(EXAMPLES / 'sets.model')
        with pytest.raises(ValueError, match='use its number'):
            session.apply('membership')
        assert len(session.context()) == 6
        for goal, steps in enumerate((2, 2, 1), start=1):
            session.focus(goal)
            for remaining in range(steps, 0, -1):
                hint = session.hint()
                assert hint is not None and hint['remaining'] == remaining
                number = hint['number']
                assert isinstance(number, (int, str))
                session.apply(number)
            assert session.hint() is None
        assert len(replay(session.certificate())['claims']) == 3

    def test_batch_quit(self: Self) -> None:
        """Stop at quit and report the completion state at that point."""
        args = ('construct', SQUARES, '--do', 'apply\tsquare_is_rectangle')
        stop = ('--do', 'quit', '--do', 'invalid')
        assert 'Derived' in cli_output(*args, *stop, expected=1)
        assert 'VERIFIED' in cli_output(*args, '--do', 'next', *stop)
        assert 'unexpected argument' in cli_error(*args, '--do', 'quit now')

    def test_forged_proof(self: Self) -> None:
        """Reject forged proof evidence."""
        doc = json.loads(PROOF.read_bytes())
        doc['payload']['claims'][0]['steps'][0][1] = [1]
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='reference'):
            ProofSession(GEOMETRY).verify(doc)

    def test_hint_pure(self: Self) -> None:
        """Keep hints from changing the proof."""
        session = ProofSession(GEOMETRY)
        before = session.context()
        hint = session.hint()
        assert hint is not None and hint['remaining'] == 3
        assert before == session.context()
        assert isinstance(hint['number'], (int, str))
        session.apply(hint['number'])
        hint = session.hint()
        assert hint is not None and hint['remaining'] == 2

    def test_hint_replayed(self: Self) -> None:
        """Verify the steps offered as hints."""
        session = ProofSession(GEOMETRY)
        with patch(
            'modellang_core.verification.certificates.replay',
            wraps=replay,
        ) as checker:
            assert session.hint() is not None
            checker.assert_called_once()
            assert len(checker.call_args.args[0]['payload']['claims'][0]['steps']) == 3

    def test_invalid(self: Self) -> None:
        """Reject invalid proof steps."""
        session = ProofSession(GEOMETRY)
        before = session.context()
        for number in (0, 999):
            with pytest.raises(ValueError, match='invalid application number'):
                session.apply(number)
        for name in ('unknown', 'four_sides'):
            with pytest.raises(ValueError, match='use its number'):
                session.apply(name)
        with pytest.raises(ValueError, match='invalid goal number'):
            session.focus(0)
        assert session.context() == before

    def test_isolation(self: Self) -> None:
        """Isolate the contexts of separate goals."""
        session = ProofSession(GEOMETRY)
        session.apply(1)
        session.focus('both_imply_square')
        assert [row['source'] for row in session.context()] == ['given', 'given']
        hint = session.hint()
        assert hint is not None and hint['rows'] == [1, 2]
        session.apply('recognize_square')
        assert not session.complete
        session.focus(1)
        assert len(session.context()) == 2
        with pytest.raises(ValueError, match='unfinished proof'):
            session.certificate()

    def test_manual(self: Self) -> None:
        """Apply proof steps manually."""
        session = ProofSession(SQUARES)
        session.apply('square_is_rectangle')
        session.apply('Shapes.rectangle_is_quadrilateral')
        assert session.complete
        program = checked(SQUARES.read_text(encoding='utf-8'), SQUARES)
        assert session.certificate() == certificate(program)
        assert session.choices() == []
        assert session.hint() is None

    def test_missing_goal(self: Self) -> None:
        """Handle a missing proof obligation."""
        doc = json.loads(PROOF.read_bytes())
        doc['payload']['claims'].pop()
        doc['sha256'] = digest(doc['payload'])
        replay(doc)
        with pytest.raises(ValueError, match='source obligations'):
            ProofSession(GEOMETRY).verify(doc)

    def test_only_horn(self: Self) -> None:
        """Restrict construction to Horn goals."""
        with pytest.raises(ValueError, match='Horn'):
            ProofSession(EXAMPLES / 'search/logic.model')

    def test_repl(self: Self) -> None:
        """Construct a proof in the REPL."""
        script = 'help\ncontext\nchoices\n\napply 0\nnext\nnext\nquit\n'
        code, out, err = invoke('construct', SQUARES, source=script)
        assert code == 0
        assert 'VERIFIED' in out
        assert 'invalid application' in err

    def test_unavailable_step(self: Self) -> None:
        """Reject a replayed hint absent from the available applications."""
        session = ProofSession(GEOMETRY)
        before = session.context()
        with (
            patch.object(session, 'choices', return_value=[]),
            pytest.raises(ValueError, match='replayed step unavailable'),
        ):
            session.hint()
        assert session.context() == before

    def test_undo(self: Self) -> None:
        """Undo an applied step."""
        session = ProofSession(SQUARES)
        session.apply(1)
        session.apply(1)
        session.undo()
        assert not session.complete
        hint = session.hint()
        assert hint is not None and hint['remaining'] == 1
        session.reset()
        assert len(session.context()) == 1
        with pytest.raises(ValueError, match='no step to undo'):
            session.undo()

    def test_unknown_command(self: Self) -> None:
        """Reject an unrecognized batch action."""
        assert 'unknown command' in cli_error('construct', GEOMETRY, '--do', 'typo')


class TestConstructionFiles(FileSuite):
    """Check saved sessions and certificate files in isolated workspaces."""

    filename = 'progress.modelsession'

    def test_batch(self: Self) -> None:
        """Compare batch export with the example certificate."""
        actions = ('next', 'next', 'focus 2', 'next', f'export {self.path}')
        options = [arg for action in actions for arg in ('--do', action)]
        args = ('construct', str(GEOMETRY), '--resume', str(SESSION), *options)
        cli_output(*args)
        assert self.path.read_bytes() == PROOF.read_bytes()
        cli_output('construct', GEOMETRY, '--check', self.path)
        cli_error(*args)

    @pytest.mark.parametrize('ending', ['\r\n', '\r'])
    @pytest.mark.parametrize(
        'path',
        [GEOMETRY, EXAMPLES / 'sets.model'],
        ids=['typed', 'implicit'],
    )
    def test_buffer_resume(
        self: Self,
        path: Path,
        ending: str,
    ) -> None:
        """
        Resume an in-memory draft against its equivalent on-disk source.

        Parameters
        ----------
        path : Path
            Original ontology on disk.
        ending : str
            Line separator in the editor buffer.
        """
        source = path.read_text(encoding='utf8').replace('\n', ending)
        draft = ProofSession(path, source=source)
        draft.apply(1)
        draft.save(self.path)
        restored = ProofSession.resume(path, self.path)
        assert restored.context() == draft.context()
        assert restored.lock == draft.lock

    def test_imported_buffer(self: Self) -> None:
        """Normalize imported newlines while retaining real source edits."""
        entry = EXAMPLES / 'modules/gallery.model'
        library = (entry.parent / 'lib/geometry.model').resolve()
        source = library.read_text(encoding='utf8').replace('\n', '\r\n')
        ProofSession(entry).save(self.path)
        overlay = {library: source}
        token = BUFFERS.set(overlay)
        try:
            ProofSession.resume(entry, self.path)
            overlay[library] += '# changed\r\n'
            with pytest.raises(ValueError, match='mismatch'):
                ProofSession.resume(entry, self.path)
        finally:
            BUFFERS.reset(token)

    def test_no_partial_certificate(self: Self) -> None:
        """Prevent export of incomplete proofs."""
        error = cli_error('construct', GEOMETRY, '--do', f'export {self.path}')
        assert 'unfinished proof' in error
        assert not self.path.exists()

    def test_resume(self: Self) -> None:
        """Resume a saved session."""
        session = ProofSession(GEOMETRY)
        session.apply('as_rhombus')
        session.focus(2)
        session.apply('recognize_square')
        session.save(self.path)
        resumed = ProofSession.resume(GEOMETRY, self.path)
        assert session.goals() == resumed.goals()
        assert session.current == resumed.current
        assert session.context() == resumed.context()
        with pytest.raises(FileExistsError):
            session.save(self.path)

    def test_save_at_eof(self: Self) -> None:
        """Resume an unfinished interactive session after end of input."""
        script = f'apply 1\nundo\nnext\nreset\nnext\nsave {self.path}\n'
        output = cli_output('construct', SQUARES, source=script, expected=1)
        assert 'Derived ?x is a Shapes.Rectangle' in output
        assert 'Saved' in output
        report = cli_output('construct', SQUARES, '--resume', self.path, '--do', 'next')
        assert 'VERIFIED all obligations' in report

    def test_source_changed(self: Self) -> None:
        """Detect changes to the original source."""
        path = self.path.with_suffix('.model')
        path.write_bytes(GEOMETRY.read_bytes() + b'\n# changed\n')
        with pytest.raises(ValueError, match='mismatch'):
            ProofSession.resume(path, SESSION)

    def test_tampered(self: Self) -> None:
        """Reject a modified session."""
        doc = json.loads(SESSION.read_bytes())
        doc['steps'][0][0][2][-1] = 'Geometry.Quadrilateral'
        self.path.write_text(json.dumps(doc), encoding='utf-8')
        with pytest.raises(ValueError, match='invalid saved'):
            ProofSession.resume(GEOMETRY, self.path)

    def test_unreachable(self: Self) -> None:
        """Handle unreachable conclusions."""
        path = self.path.with_suffix('.model')
        path.write_text(
            'ontology: Open\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Square\n  - Tile is_a Circle\n',
        )
        session = ProofSession(path)
        assert session.current == 2
        assert session.hint() is None
        output = cli_output('construct', path, '--do', 'hint', expected=1)
        assert 'No proof in signed Horn closure' in output


# !SECTION
