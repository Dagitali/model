"""
:mod:`tests.integration.math.test_i_integers` module.

Check exact integer evaluation and quantified proofs through the CLI.
"""

from typing import Self

import pytest

from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output

# SECTION: TESTS


class TestIntegerExpressions:
    """Exercise concrete and quantified uses of integer operators."""

    def test_divisibility(self: Self) -> None:
        """Evaluate signed residues and prove integer identities."""
        lines = cli_output('run', EXAMPLES / 'algebra/divisibility.model').splitlines()
        assert 'greatest_common_factor = 12' in lines
        assert 'least_common_multiple = 720' in lines
        assert 'negative_residue = 11' in lines
        assert 'PROVED theorem Divisibility.multiples' in lines
        assert 'PROVED theorem Divisibility.parity' in lines

    @pytest.mark.parametrize(
        ('expression', 'reason'),
        [
            ('mod(?n, ?n) = 0', 'positive integer constant'),
            ('congruent(?n, 1, ?n)', 'positive integer constant'),
            ('mod(?n / 2, 3) = 0', 'mod requires integers'),
            ('gcd(?n, 2) = 1', 'require concrete arguments'),
            ('lcm(2, ?n) = 0', 'require concrete arguments'),
        ],
    )
    def test_invalid_quantified_operands(
        self: Self,
        expression: str,
        reason: str,
    ) -> None:
        """
        Reject invalid symbolic operands before attempting a proof.

        Parameters
        ----------
        expression : str
            Formula using an unsupported operand.
        reason : str
            Expected diagnostic fragment.
        """
        source = (
            'ontology: T\nversion: 1\ntheorems:\n'
            f'  claim: ∀ ?n: Integer. {expression}\n'
        )
        assert reason in cli_error('run', '-', source=source)

    @pytest.mark.parametrize(
        ('claim', 'verdict'),
        [
            ('∀ ?n: Integer. ?n / 3 * 3 = ?n', 'PROVED'),
            ('∀ ?n: Integer. 0 ∣ ?n ⇔ ?n = 0', 'PROVED'),
            ('∀ ?n: Integer. divides(-3, ?n) ⇔ mod(?n, 3) = 0', 'PROVED'),
            ('∀ ?n: Integer. congruent(?n, -1, 3) ⇔ mod(?n, 3) = 2', 'PROVED'),
            ('∀ ?n: Integer. mod(?n, 2) = 0', 'REFUTED'),
            ('∃ ?n: Integer. ?n = 1/2', 'REFUTED'),
        ],
    )
    def test_quantified_claims(
        self: Self,
        claim: str,
        verdict: str,
    ) -> None:
        """
        Check verdicts and exit codes for true and false integer claims.

        Parameters
        ----------
        claim : str
            Quantified theorem to check.
        verdict : str
            Expected proof outcome.
        """
        source = f'ontology: T\nversion: 1\ntheorems:\n  claim: {claim}\n'
        status = 0 if verdict == 'PROVED' else 1
        lines = cli_output('run', '-', source=source, expected=status).splitlines()
        assert f'{verdict} theorem T.claim' in lines


# !SECTION
