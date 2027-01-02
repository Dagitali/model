"""
:mod:`tests.integration.logic.test_i_learning` module.

Test proposed changes to Horn theories.

Notes
-----
Exercise approval, rejection, undo, and stale proposals.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core import Repl
from modellang_core.kernel import replay
from tests import EXAMPLES
from tests.support.learning import BRIDGE, FACT, RHOMBUS_RULE, SQUARES
from tests.support.repl import ReplSuite, run_script

# SECTION: TESTS


class TestLearning(ReplSuite):
    """Exercise proposed changes to Horn theories."""

    def test_approved(self: Self) -> None:
        """Apply an approved proposal."""
        self.send(*BRIDGE, ':learn')
        report = self.send(':approve 1', 'Why?')
        assert 'ASSUMED' in report
        assert 'ASSUMPTION 1' in report
        assert 'PROVED' in report
        assert '[ASSUMPTION 1]' in self.send('Tile is a square.', 'Is it a rhombus?')
        assert 'ASSUMPTION' not in self.send('Is it a rectangle?', 'Why?')
        self.assert_rejected(':approve 1', 'select a listed number')

    def test_custom(self: Self) -> None:
        """Evaluate a custom proposal."""
        self.send('Every square is a rectangle.', 'Is every square a polygon?')
        before = self.shell.source
        for premise, reason in [
            ('?z is_a Square ⇒ ?z is_a Polygon', 'requested implication'),
            ('Tile is_a Person', 'no longer proves'),
            ('?x is_a Rectangle ⇒ ?z is_a Polygon', 'Unbound variable'),
            ('A is_a B ⇒ A is_a C ⇒ A is_a D', 'one Horn rule'),
        ]:
            self.assert_rejected(':propose ' + premise, reason)
        self.send(':propose ?z is_a Rectangle ⇒ ?z is_a Polygon')
        assert before == self.shell.source
        assert 'PROVED' in self.send(':approve 1')

    def test_fact_and_rule_name_collision(self: Self) -> None:
        """Keep an unrelated rule out of a marked fact's proof and impact."""
        self.send(*FACT, ':learn', ':approve 1')
        self.send(':rule assumption_1: ?x is_a Rectangle ⇒ ?x is_a Polygon')
        report = self.send('Is Tile a polygon?', 'Why?')
        assert 'PROVED' in report
        assert 'ASSUMPTION 1' not in report
        assert 'ASSUMPTION 1' in self.send('Is Tile a rhombus?', 'Why?')
        preview = self.send(':impact 1')
        assert 'STILL PROVED · Tile is_a Polygon' not in preview
        assert 'NO LONGER DERIVED · Tile is_a Rhombus' in preview
        self.send(':retract 1')
        assert 'PROVED' in self.send('Is Tile a polygon?')
        assert 'UNKNOWN' in self.send('Is Tile a rhombus?')

    def test_ground(self: Self) -> None:
        """Suggest a ground premise."""
        report = self.send(*FACT, ':learn')
        assert 'Rule recognize needs Tile has_a equal_side_count 4' in report
        self.send(':approve 1')
        assert 'ASSUMPTION 1' in self.send('Why?')
        assert '[ASSUMPTION 1]' in self.send('Does Tile have four equal sides?')
        assert 'UNKNOWN' in self.send('Block is a rectangle.', 'Is it a rhombus?')

    def test_hypothetical(self: Self) -> None:
        """Preview a hypothetical premise."""
        self.send(*BRIDGE)
        original = self.shell.source
        with patch(
            'modellang_core.verification.certificates.replay',
            wraps=replay,
        ) as verifier:
            report = self.send(':learn')
            verifier.assert_called_once()
        assert RHOMBUS_RULE in report
        assert original == self.shell.source
        assert 'do not establish' in self.send('Why?')
        assert 'UNKNOWN' in self.send('Is it a rhombus?')

    def test_inference_help(self: Self) -> None:
        """Keep the question and pending proposal while displaying help."""
        self.send(*BRIDGE, ':learn')
        explanation = self.send(':why')
        self.send(':help infer', ':infer --help', ':infer prove -h')
        assert self.send(':why') == explanation
        assert 'ASSUMED' in self.send(':approve 1')

    @pytest.mark.parametrize(
        'command',
        [
            ':infer prove Tile is_a Square',
            ':infer select ?x where ?x is_a Square',
            ':infer evaluate degree(Warm, 24)',
            ':infer prove',
        ],
    )
    def test_inference_replaces_question(
        self: Self,
        command: str,
    ) -> None:
        """
        Discard stale answers even when inference reports a diagnostic.

        Parameters
        ----------
        command : str
            Inference request following a pending learning proposal.
        """
        self.send(*BRIDGE, ':learn')
        source = self.shell.source
        self.send(command)
        assert self.shell.source == source
        self.assert_rejected(':why', 'Ask a yes/no question first')
        self.assert_rejected(':learn', 'UNKNOWN answer first')
        self.assert_rejected(':approve 1', 'select a listed number')

    def test_invalid_number(self: Self) -> None:
        """Reject an invalid proposal number."""
        self.send(*BRIDGE, ':learn')
        for n in ['0', '2', 'yes', '-1']:
            self.assert_rejected(':approve ' + n, 'select a listed number')
        assert '# MODEL assumption' not in self.shell.source

    def test_minimal_bridge(self: Self) -> None:
        """Omit redundant consequences from a proposed rule."""
        self.send(*SQUARES, 'Is Tile a circle?', ':learn')
        (proposal,) = self.shell.proposals
        assert proposal.statement == '?x is_a Square ⇒ ?x is_a Circle'

    def test_multiple_missing(self: Self) -> None:
        """Identify multiple unresolved premises."""
        self.send(FACT[0], 'Is Tile a rhombus?')
        result = self.send(':learn')
        assert 'Tile is_a Rectangle' in result
        assert 'Tile has_a equal_side_count 4' in result
        assert not self.shell.proposals

    def test_multivariable(self: Self) -> None:
        """Check rules with several variables."""
        self.send(
            ':rule ancestry: ?x parent ?y ∧ ?y parent ?z ⇒ ?x grandparent ?z',
            'Ada parent Betty',
            ':ask Ada grandparent Carl',
            ':learn',
        )
        assert self.shell.proposals[0].statement == 'Betty has_a parent Carl'
        assert 'PROVED' in self.send(':approve 1')

    def test_no_evidence(self: Self) -> None:
        """Handle absent supporting evidence."""
        self.send(SQUARES[0], 'Is Tile a circle?', ':learn')
        assert not self.shell.proposals
        self.assert_rejected(
            ':propose Tile is_a Circle',
            'other than the requested fact',
        )
        self.assert_rejected(':approve 1', 'select a listed number')

    def test_proposal_limit(self: Self) -> None:
        """Skip contradictory trials before counting five valid proposals."""
        rules = [f':rule r{i}: ?x is_a A{i} ⇒ ?x is_a Goal' for i in range(7)]
        self.send(*rules, '¬Tile is_a A0', 'Is Tile a goal?')
        before = self.shell.source
        self.send(':learn')
        statements = [p.statement for p in self.shell.proposals]
        assert statements == [f'Tile is_a A{i}' for i in range(1, 6)]
        assert self.shell.source == before

    def test_recursive(self: Self) -> None:
        """Handle recursive rule dependencies."""
        self.send(
            ':rule top: ?x is_a B ⇒ ?x is_a A',
            ':rule bottom: ?x is_a C ⇒ ?x is_a B',
            ':rule cycle: ?x is_a A ⇒ ?x is_a C',
            'Is Tile a A?',
            ':learn',
        )
        statements = [p.statement for p in self.shell.proposals]
        assert statements == ['Tile is_a B', 'Tile is_a C']
        self.send(':approve 2')
        assert 'ASSUMPTION 1 · Tile is_a C' in self.send('Why?')

    def test_rejection(self: Self) -> None:
        """Leave the theory intact after rejection."""
        self.send(*FACT, ':learn')
        before = self.shell.source
        self.send(':reject')
        assert before == self.shell.source
        self.assert_rejected(':approve 1', 'select a listed number')

    def test_script(self: Self) -> None:
        """Replay a learning script."""
        out = run_script('learning')
        assert 'PROVED Tile is_a Rhombus [ASSUMPTION 1]' in out

    @pytest.mark.parametrize(
        'change',
        [
            ':undo',
            ':new',
            'Tile is a square.',
            'Is every square a rectangle?',
            ':alias pupil = Student',
        ],
    )
    def test_stale(
        self: Self,
        change: str,
    ) -> None:
        """
        Reject proposals invalidated by a later command.

        Parameters
        ----------
        change : str
            Turn that invalidates the proposed assumption.
        """
        self.send(*BRIDGE, ':learn', change)
        self.assert_rejected(':approve 1', 'select a listed number')

    def test_unbound_premise(self: Self) -> None:
        """Do not invent a witness for an unresolved relation."""
        self.send(':rule chain: ?x parent ?y ⇒ ?x is_a Adult', 'Is Ada an Adult?')
        assert 'unresolved conditions' in self.send(':learn')
        assert not self.shell.proposals

    def test_undo(self: Self) -> None:
        """Undo an approved change."""
        self.send(*BRIDGE)
        before = self.shell.source
        self.send(':learn', ':approve 1', ':undo')
        assert before == self.shell.source
        assert 'UNKNOWN' in self.send('Is it a rhombus?')
        assert 'No approved' in self.send(':assumptions')

    def test_unsupported(self: Self) -> None:
        """Handle unsupported theories."""
        self.shell = Repl(EXAMPLES / 'analogy/ecology.model')
        self.send('Is every organism a tree?')
        self.assert_rejected(':learn', 'signed Horn')


# !SECTION
