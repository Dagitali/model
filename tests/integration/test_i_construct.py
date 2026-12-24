"""
:mod:`tests.integration.test_i_construct` module.

Test interactive Horn proof construction.

Notes
-----
Check that hints can be replayed and that undo restores the proof state.
"""

import json
from collections.abc import Callable
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import ProofSession, certificates
from modellang_core.certificates import checked
from modellang_core.kernel import digest, replay
from modellang_core.logic import Program
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output, invoke
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


GEOMETRY = EXAMPLES / 'construct/geometry.model'
SQUARES = EXAMPLES / 'proofs/squares.model'
SESSION = GEOMETRY.with_suffix('.modelsession')
PROOF = GEOMETRY.with_suffix('.modelproof')
AUTOMATIC_CERTIFICATE: Callable[[Program], dict[str, object]] = certificates.certificate


# !SECTION


# SECTION: TESTS


class TestConstruction(FileSuite):
    """Exercise interactive Horn proof construction."""

    filename = 'progress.modelsession'

    def test_hint_pure(self: Self) -> None:
        """Keep hints from changing the proof."""
        s = ProofSession(GEOMETRY)
        before = s.context()
        h = s.hint()
        assert h is not None
        assert h['remaining'] == 3
        assert before == s.context()
        assert isinstance(h['number'], (int, str))
        s.apply(h['number'])
        h = s.hint()
        assert h is not None
        assert h['remaining'] == 2

    def test_hint_replayed(self: Self) -> None:
        """Verify the steps offered as hints."""
        s = ProofSession(GEOMETRY)
        with patch('modellang_core.certificates.replay', wraps=replay) as checker:
            s.hint()
            assert len(checker.call_args.args[0]['payload']['claims'][0]['steps']) == 3

    def test_manual(self: Self) -> None:
        """Apply proof steps manually."""
        s = ProofSession(SQUARES)
        s.apply('square_is_rectangle')
        s.apply('Shapes.rectangle_is_quadrilateral')
        assert s.complete
        program = checked(SQUARES.read_text(encoding='utf8'), SQUARES)
        assert s.certificate() == AUTOMATIC_CERTIFICATE(program)
        assert s.choices() == []
        assert s.hint() is None

    def test_isolation(self: Self) -> None:
        """Isolate the contexts of separate goals."""
        s = ProofSession(GEOMETRY)
        s.apply(1)
        s.focus('both_imply_square')
        assert [r['source'] for r in s.context()] == ['given', 'given']
        hint = s.hint()
        assert hint is not None and hint['rows'] == [1, 2]
        s.apply('recognize_square')
        assert not s.complete
        s.focus(1)
        assert len(s.context()) == 2
        with pytest.raises(ValueError, match='unfinished proof'):
            s.certificate()

    def test_ambiguous(self: Self) -> None:
        """Require a unique step selection."""
        s = ProofSession(EXAMPLES / 'sets.model')
        with pytest.raises(ValueError, match='use its number'):
            s.apply('membership')
        assert len(s.context()) == 6
        for goal, steps in enumerate((2, 2, 1), start=1):
            s.focus(goal)
            for remaining in range(steps, 0, -1):
                hint = s.hint()
                assert hint is not None and hint['remaining'] == remaining
                number = hint['number']
                assert isinstance(number, (int, str))
                s.apply(number)
            assert s.hint() is None
        assert len(replay(s.certificate())['claims']) == 3

    def test_invalid(self: Self) -> None:
        """Reject invalid proof steps."""
        s = ProofSession(GEOMETRY)
        for key in (0, 999, 'unknown', 'four_sides'):
            reason = (
                'invalid application number'
                if isinstance(key, int)
                else 'use its number'
            )
            with pytest.raises(ValueError, match=reason):
                s.apply(key)
        with pytest.raises(ValueError, match='invalid goal number'):
            s.focus(0)
        assert len(s.context()) == 1

    def test_undo(self: Self) -> None:
        """Undo an applied step."""
        s = ProofSession(SQUARES)
        s.apply(1)
        s.apply(1)
        s.undo()
        assert not s.complete
        hint = s.hint()
        assert hint is not None and hint['remaining'] == 1
        s.reset()
        assert len(s.context()) == 1
        with pytest.raises(ValueError, match='no step to undo'):
            s.undo()

    def test_unreachable(self: Self) -> None:
        """Handle unreachable conclusions."""
        p = self.path.with_suffix('.model')
        p.write_text(
            'ontology: Open\ninstances:\n  Tile: Square\nproofs:\n  - Tile is_a Square\n  - Tile is_a Circle\n',
        )
        s = ProofSession(p)
        assert s.current == 2
        assert s.hint() is None
        output = cli_output('construct', p, '--do', 'hint', expected=1)
        assert 'No proof in positive Horn closure' in output

    def test_only_horn(self: Self) -> None:
        """Restrict construction to Horn goals."""
        with pytest.raises(ValueError, match='Horn'):
            ProofSession(EXAMPLES / 'search/logic.model')

    def test_resume(self: Self) -> None:
        """Resume a saved session."""
        s = ProofSession(GEOMETRY)
        s.apply('as_rhombus')
        s.focus(2)
        s.apply('recognize_square')
        s.save(self.path)
        r = ProofSession.resume(GEOMETRY, self.path)
        assert s.goals() == r.goals()
        assert s.current == r.current
        assert s.context() == r.context()
        with pytest.raises(FileExistsError):
            s.save(self.path)

    def test_tampered(self: Self) -> None:
        """Reject a modified session."""
        doc = json.loads(SESSION.read_text(encoding='utf8'))
        doc['steps'][0][0][2][-1] = 'Geometry.Quadrilateral'
        self.path.write_text(json.dumps(doc))
        with pytest.raises(ValueError, match='invalid saved'):
            ProofSession.resume(GEOMETRY, self.path)

    def test_source_changed(self: Self) -> None:
        """Detect changes to the original source."""
        p = self.path.with_suffix('.model')
        p.write_text(GEOMETRY.read_text(encoding='utf8') + '\n# changed\n')
        with pytest.raises(ValueError, match='mismatch'):
            ProofSession.resume(p, SESSION)

    def test_alternative_proof(self: Self) -> None:
        """Accept an alternative valid derivation."""
        doc = json.loads(PROOF.read_text(encoding='utf8'))
        program = checked(GEOMETRY.read_text(encoding='utf8'), GEOMETRY)
        assert doc != AUTOMATIC_CERTIFICATE(program)
        ProofSession(GEOMETRY).verify(doc)

    def test_missing_goal(self: Self) -> None:
        """Handle a missing proof obligation."""
        doc = json.loads(PROOF.read_text(encoding='utf8'))
        doc['payload']['claims'].pop()
        doc['sha256'] = digest(doc['payload'])
        replay(doc)
        with pytest.raises(ValueError, match='source obligations'):
            ProofSession(GEOMETRY).verify(doc)

    def test_forged_proof(self: Self) -> None:
        """Reject forged proof evidence."""
        doc = json.loads(PROOF.read_text(encoding='utf8'))
        doc['payload']['claims'][0]['steps'][0][1] = [1]
        doc['sha256'] = digest(doc['payload'])
        with pytest.raises(ValueError, match='reference'):
            ProofSession(GEOMETRY).verify(doc)

    def test_repl(self: Self) -> None:
        """Construct a proof in the REPL."""
        commands = ['help', 'context', 'choices', 'apply 0', 'next', 'next', 'quit']
        with patch('builtins.input', side_effect=commands):
            code, out, err = invoke('construct', SQUARES)
        assert code == 0
        assert 'VERIFIED' in out
        assert 'invalid application' in err

    def test_batch(self: Self) -> None:
        """Compare batch export with the example certificate."""
        actions = ('next', 'next', 'focus 2', 'next', f'export {self.path}')
        options = [arg for action in actions for arg in ('--do', action)]
        args = ('construct', str(GEOMETRY), '--resume', str(SESSION), *options)
        cli_output(*args)
        assert self.path.read_bytes() == PROOF.read_bytes()
        cli_output('construct', GEOMETRY, '--check', self.path)
        cli_error(*args)

    def test_no_partial_certificate(self: Self) -> None:
        """Prevent export of incomplete proofs."""
        cli_error('construct', GEOMETRY, '--do', f'export {self.path}')
        assert not self.path.exists()


# !SECTION
