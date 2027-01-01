"""
:mod:`tests.integration.reasoning.test_i_answers` module.

Check explanations, implication direction, and inconclusive outcomes.
"""

import subprocess
import sys
from typing import Self
from unittest.mock import patch

from modellang_core import Repl
from modellang_core.kernel import replay
from tests import EXAMPLES, ROOT
from tests.support.learning import SQUARES
from tests.support.repl import ReplSuite

# SECTION: TESTS


class TestAnswers(ReplSuite):
    """Explain the same premises without changing the active session."""

    def test_no_converse(self: Self) -> None:
        """Avoid inferring the converse of a rule."""
        self.send(*SQUARES)
        assert 'PROVED' in self.send('Is every square a quadrilateral?')
        assert 'Assume x is a square' in self.send('Why?')
        assert 'UNKNOWN' in self.send('Is every rectangle a square?')
        explanation = self.send('Why?')
        assert 'Rectangle(@1) = true, Square(@1) = false' in explanation
        assert 'opposite has not been proved' in explanation

    def test_refutation(self: Self) -> None:
        """Explain a refuted statement."""
        source = """ontology: Logic
version: 1
classes:
  - Bird
individuals:
  - Ada
axioms:
  excluded: ¬Bird(Ada)"""
        self.send(':replace', *source.splitlines(), ':end')
        assert 'DISPROVED' in self.send('Is Ada a bird?')
        assert 'excluded' in self.send('Why?')

    def test_replayed_explanation(self: Self) -> None:
        """Explain a replayed derivation."""
        self.send(*SQUARES)
        before = self.shell.source
        with patch(
            'modellang_core.verification.certificates.replay',
            wraps=replay,
        ) as checker:
            result = self.send('Is Tile a quadrilateral?')
            checker.assert_called_once()
        assert 'PROVED' in result
        proof = self.send('Why?')
        for text in [
            'Given Tile is a square',
            'Every square is a rectangle',
            'Every rectangle is a quadrilateral',
            'Therefore Tile is a quadrilateral',
        ]:
            assert text in proof
        assert self.send(':why') == proof
        assert before == self.shell.source

    def test_solver_timeout(self: Self) -> None:
        """Report inconclusive reasoning and preserve the solver's reason."""
        self.shell = Repl(EXAMPLES / 'analogy/ecology.model')
        timeout = dict(status='UNKNOWN', reason='timeout')
        with patch('modellang_core.logic.proofs.search.solve', return_value=timeout):
            assert 'INCONCLUSIVE' in self.send('Is every tree an organism?')
        assert self.send('Why?').strip() == 'timeout'

    def test_typed(self: Self) -> None:
        """Use typed declarations in conversation."""
        self.shell = Repl(EXAMPLES / 'analogy/ecology.model')
        assert 'PROVED' in self.send('Is every tree an organism?')
        assert 'Solver evidence' in self.send('Why?')
        assert 'UNKNOWN' in self.send('Is every organism a tree?')

    def test_temporary_questions(self: Self) -> None:
        """Keep ground, universal, and selection requests out of premises."""
        self.send(*SQUARES)
        before = self.shell.source
        for question, expected in (
            ('Is Tile a rectangle?', 'PROVED'),
            ('Is every rectangle a square?', 'UNKNOWN'),
            ('Which objects are squares?', 'Tile'),
        ):
            assert expected in self.send(question)
            assert self.shell.source == before


class TestSDKIsolation:
    """Exercise SDK requests in a fresh interpreter."""

    def test_without_repl(self: Self) -> None:
        """Ask and select without importing the shell or its help topics."""
        script = """
import sys
from modellang_core import v1

path = 'examples/negation.model'
assert v1.ask('Tile is_a Square', file=path)['status'] == 'PROVED'
assert v1.select('?x where ?x is_a Square', file=path)['rows'] == [['Tile']]
assert 'modellang_core.cli' not in sys.modules
assert 'modellang_core.interactive.repl' not in sys.modules
assert 'modellang_core.interactive.repl_help' not in sys.modules
from modellang_core import Repl
from modellang_core.interactive.repl import Repl as Shell
assert Repl is Shell
assert 'modellang_core.runtime.reporting' not in sys.modules
from modellang_core import run
from modellang_core.runtime.execution import run as runner
assert run is runner
"""
        subprocess.run([sys.executable, '-c', script], cwd=ROOT, check=True)


# !SECTION
