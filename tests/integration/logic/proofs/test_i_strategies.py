"""
:mod:`tests.integration.logic.proofs.test_i_strategies` module.

Exercise proof strategies through the CLI.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output

# SECTION: TESTS


class TestProofStrategies:
    """Verify explicit strategies and refutations."""

    def test_direct_strategy(self: Self) -> None:
        """Check quantified lemmas and constant arithmetic conclusions."""
        source = """ontology: Logic
version: 1
classes:
  - A
lemmas:
  either: ∀ ?x. A(?x) ∨ ¬A(?x)
theorems:
  identity: ∀ ?x. A(?x) ⇒ A(?x)
  constant: ∀ ?n: Natural. 1 = 1
strategies:
  either: direct
  identity: direct
  constant: direct
"""
        report = cli_output('prove', '-', source=source)
        assert 'Take arbitrary ?x.' in report
        assert 'PROVED lemma Logic.either' in report
        assert 'PROVED theorem Logic.identity' in report
        assert 'PROVED theorem Logic.constant' in report

    def test_methods(self: Self) -> None:
        """Check evidence for the supported methods."""
        out = cli_output('prove', EXAMPLES / 'proofs/strategies.model')
        assert out.count('PROVED theorem') == 7
        for method in ('cases', 'structural_induction'):
            src = f'ontology: Bad\nversion: 1\ntheorems:\n  bad: ∀ ?x: Natural. ?x = 0\nstrategies:\n  bad: {method}'
            result = cli_output('prove', '-', source=src, expected=1)
            assert 'REFUTED theorem Bad.bad' in result


# !SECTION
