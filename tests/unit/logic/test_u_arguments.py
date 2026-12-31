"""
:mod:`tests.unit.logic.test_u_arguments` module.

Check named deductions independently of certificate generation.
"""

from typing import Self

import pytest

from modellang_core.language.syntax import Facts, parse
from modellang_core.logic.arguments import explain_arguments

# SECTION: CONSTANTS

HEADER = 'ontology: Test\nversion: 1\npropositions:\n  - P\n  - Q\n  - R\n'

# !SECTION


# SECTION: FUNCTIONS


def explain(
    body: str,
) -> str:
    """
    Explain a small argument over three available propositions.

    Parameters
    ----------
    body : str
        Axioms and conclusions to parse.

    Returns
    -------
    str
        Explanation based on the parsed formulas.
    """
    facts = parse(HEADER + body)[1]
    assert isinstance(facts, Facts)
    return explain_arguments(facts)


# !SECTION


# SECTION: TESTS


class TestArguments:
    """Check that step references and counterexamples have valid support."""

    def test_chain(self: Self) -> None:
        """Apply implications out of order without assuming their converses."""
        report = explain(
            'axioms:\n  last: Q → R\n  first: P → Q\n  start: P\n'
            'theorems:\n  goal: R\n',
        )
        assert '4. Q (modus ponens, 3 and 2)' in report
        assert '5. R (modus ponens, 4 and 1)' in report

    def test_compound(self: Self) -> None:
        """Match negation against the whole consequent."""
        report = explain(
            'axioms:\n  rule: P → (Q ∨ R)\n  denied: not (Q or R)\n'
            'theorems:\n  goal: not P\n',
        )
        assert '3. ¬P (modus tollens, 2 and 1)' in report

    def test_constants(self: Self) -> None:
        """A false constant needs no proposition assignment."""
        report = explain('theorems:\n  no: false\n  yes: true\n')
        assert 'Counterexample: no variables' in report
        assert 'VALID: true follows.' in report

    def test_cycle(self: Self) -> None:
        """Cyclic implications cannot establish either antecedent."""
        report = explain(
            'axioms:\n  forward: P → Q\n  reverse: Q → P\ntheorems:\n  goal: P\n',
        )
        assert 'Counterexample: P = false, Q = false.' in report
        assert 'modus ponens' not in report

    def test_fallback(self: Self) -> None:
        """Prove by cases without attributing a spurious inference rule."""
        report = explain(
            'axioms:\n  either: P ∨ Q\n  left: P → R\n  right: Q → R\n'
            'theorems:\n  goal: R\n',
        )
        assert 'truth-table check, 3 satisfying assignments' in report
        assert 'modus' not in report

    def test_inconsistent(self: Self) -> None:
        """Reject an unchecked contradiction instead of inferring anything."""
        with pytest.raises(ValueError, match='inconsistent premises'):
            explain('axioms:\n  no: false\ntheorems:\n  goal: R\n')

    def test_independent_claims(self: Self) -> None:
        """An unproved lemma cannot supply a later theorem's premise."""
        report = explain(
            'axioms:\n  rule: P → Q\nlemmas:\n  guess: P\ntheorems:\n  goal: Q\n',
        )
        assert report.count('INVALID:') == 2
        assert report.count('P = false, Q = false') == 2

    def test_reiteration(self: Self) -> None:
        """Identify the original axiom when the conclusion repeats it."""
        report = explain('axioms:\n  start: P\ntheorems:\n  goal: P\n')
        assert '2. P (reiteration of 1)' in report


# !SECTION
