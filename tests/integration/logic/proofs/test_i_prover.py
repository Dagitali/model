"""
:mod:`tests.integration.logic.proofs.test_i_prover` module.

Check first-order proof outcomes against complete ontologies.
"""

from typing import Self

from tests import EXAMPLES
from tests.support.cli import cli_output, execute

# SECTION: TESTS


class TestEntailment:
    """Check proof examples with quantified claims."""

    def test_foundations(self: Self) -> None:
        """Check the foundational proof cases."""
        out = cli_output('prove', EXAMPLES / 'proofs' / 'foundations.model')
        assert out.count('PROVED theorem') == 15

    def test_unnamed_witness(self: Self) -> None:
        """Allow an unnamed existential witness."""
        path = EXAMPLES / 'logic/mentors.model'
        ok, out = execute(path.read_text(encoding='utf-8'))
        assert ok
        assert 'PROVED theorem Mentors.two_people' in out
        assert '?s\nMentors.Ada' in out


# !SECTION
