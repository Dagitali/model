"""
:mod:`tests.integration.logic.test_i_arguments` module.

Exercise valid and invalid propositional arguments through the CLI.
"""

from pathlib import Path
from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output

# SECTION: CONSTANTS

LOGIC = EXAMPLES / 'logic'

# !SECTION


# SECTION: TESTS


class TestArgumentExplanations:
    """Keep entailment explanations separate from portable Horn proofs."""

    def test_affirming_the_consequent(self: Self) -> None:
        """Distinguish failure of entailment from proof of the negation."""
        path = LOGIC / 'affirming-the-consequent.model'
        report = cli_output('explain', path)
        assert 'INVALID: P does not follow.' in report
        assert 'Counterexample: P = false, Q = true.' in report
        assert 'Affirming the consequent' in report
        assert 'UNKNOWN theorem' in cli_output('prove', path, expected=1)

    def test_counterexample_order(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Qualifying local names must preserve the first falsifying assignment.

        Parameters
        ----------
        tmp_path : Path
            Workspace for two modules with independent propositions.
        """
        (tmp_path / 'base.model').write_text(
            'ontology: Base\nversion: 1\npropositions:\n  - P\n',
            encoding='utf8',
        )
        path = tmp_path / 'local.model'
        path.write_text(
            'ontology: Local\nversion: 1\nimports:\n  lib: base.model\n'
            'propositions:\n  - A\ntheorems:\n  guess: A iff lib.P\n',
            encoding='utf8',
        )
        beginner = cli_output('explain', path)
        formal = cli_output('explain', path, '--level', 'formal')
        assert 'Counterexample: A = false, Base.P = true.' in beginner
        assert formal.replace('Local.A', 'A') == beginner

    def test_first_order_definition(self: Self) -> None:
        """Do not discard first-order assumptions during enumeration."""
        source = (
            'ontology: Example\nversion: 1\nclasses:\n  - A\n'
            'definitions:\n  B(?x): A(?x)\n'
        )
        assert 'propositional axioms' in cli_error('explain', '-', source=source)

    def test_imported_premise(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Keep imported premises distinct from local propositions.

        Parameters
        ----------
        tmp_path : Path
            Directory for the entry point and its imported axioms.
        """
        (tmp_path / 'base.model').write_text(
            'ontology: Base\nversion: 1\npropositions:\n  - P\naxioms:\n  given: P\n',
            encoding='utf8',
        )
        path = tmp_path / 'local.model'
        path.write_text(
            'ontology: Local\nversion: 1\nimports:\n  lib: base.model\n'
            'propositions:\n  - P\ntheorems:\n  guess: P\n',
            encoding='utf8',
        )
        report = cli_output('explain', path)
        assert 'Base.P (axiom Base.given)' in report
        assert 'Counterexample: Base.P = true, P = false.' in report

    def test_limits(self: Self) -> None:
        """Enforce the combined variable budget before producing steps."""
        path = LOGIC / 'modus-tollens.model'
        assert '4 rows required' in cli_error('explain', path, '--max-rows', '3')
        assert 'positive' in cli_error('explain', path, '--max-rows', '0')
        assert 'signed Horn goals only' in cli_error('prove', path, '--certificate')
        assert 'text output' in cli_error('explain', path, '--format', 'latex')

    def test_modus_ponens(self: Self) -> None:
        """Cite both the antecedent and implication by number."""
        report = cli_output('explain', LOGIC / 'propositions.model')
        assert report.splitlines()[1:5] == [
            '1. P (axiom premise)',
            '2. (P → Q) (axiom implication)',
            '3. Q (modus ponens, 1 and 2)',
            'VALID: Q follows.',
        ]

    def test_modus_tollens(self: Self) -> None:
        """Keep qualified names in formal output."""
        report = cli_output(
            'explain',
            LOGIC / 'modus-tollens.model',
            '--level',
            'formal',
        )
        assert '1. ¬ModusTollens.Q' in report
        assert '3. ¬ModusTollens.P (modus tollens, 1 and 2)' in report

    def test_no_goal(self: Self) -> None:
        """Require an explicit conclusion."""
        source = 'ontology: Empty\nversion: 1\naxioms:\n  yes: true\n'
        assert 'lemma or theorem' in cli_error('explain', '-', source=source)


# !SECTION
