"""
:mod:`tests.unit.test_u_certificates` module.

Test validation of exported proof certificates.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import certificates

# SECTION: TESTS


class TestCertificatePacking:
    """Exercise certificate packing."""

    @pytest.mark.parametrize(
        ('goal', 'rule'),
        [
            ('true', 'truth'),
            ('1 = 1', 'eq_refl'),
            ('1 ∈ {1,2}', 'set_member'),
            ('{} ⊆ {1}', 'set_subset'),
            ('{2} ⊆ {1,2}', 'set_subset'),
            ('{2,1} = {1,2}', 'set_ext'),
        ],
    )
    def test_closed_deduction(
        self: Self,
        goal: str,
        rule: str,
    ) -> None:
        """
        Derive closed formulas without any embedded assumptions.

        Parameters
        ----------
        goal : str
            Formula to prove.
        rule : str
            Expected final justification.
        """
        source = f'ontology: Test\nversion: 1\ntheorems:\n  result: {goal}\n'
        payload = certificates.certificate(certificates.checked(source, None))[
            'payload'
        ]
        assert payload['axioms'] == []
        assert payload['claims'][0]['steps'][-1][0] == rule

    @pytest.mark.parametrize(
        ('premise', 'goal', 'rule'),
        [
            ('P', 'P', 'reiterate'),
            ('P ∧ Q', 'P', 'and_left'),
            ('P ∧ Q', 'Q', 'and_right'),
            ('P', 'P ∨ Q', 'or_left'),
            ('P', 'Q ∨ P', 'or_right'),
            ('P ∧ Q', 'P ⇔ Q', 'iff_true'),
            ('P', 'P xor false', 'xor_false'),
            ('P ∧ (P → Q)', 'Q', 'modus_ponens'),
            ('¬Q ∧ (P → Q)', '¬P', 'modus_tollens'),
            ('(P ∨ Q) ∧ ¬P', 'Q', 'resolution'),
        ],
    )
    def test_deduction_rule(
        self: Self,
        premise: str,
        goal: str,
        rule: str,
    ) -> None:
        """
        Replay a deduction under one compound premise.

        Parameters
        ----------
        premise, goal : str
            Propositional assumption and consequence.
        rule : str
            Expected final justification.
        """
        source = (
            'ontology: Test\nversion: 1\npropositions:\n  - P\n  - Q\n'
            f'axioms:\n  given: {premise}\ntheorems:\n  result: {goal}\n'
        )
        payload = certificates.certificate(certificates.checked(source, None))[
            'payload'
        ]
        assert payload['claims'][0]['steps'][-1][0] == rule

    def test_invalid_payload(self: Self) -> None:
        """Validate the payload before returning a certificate."""
        pack: Callable[[dict[str, object]], object] = certificates.pack
        with pytest.raises(ValueError, match='malformed certificate'):
            pack({})


# !SECTION
