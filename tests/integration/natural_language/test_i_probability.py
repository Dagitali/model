"""
:mod:`tests.integration.natural_language.test_i_probability` module.

Check the probability adapter through public imports and CLI commands.
"""

from typing import Self

import pytest

from modellang_core import decode_probability, encode_probability
from tests.support.cli import cli_error, cli_output, invoke_json

# SECTION: TESTS


class TestProbabilityLanguage:
    """Preserve controlled wording and formal meaning across interfaces."""

    def test_english(self: Self) -> None:
        """Translate probability statements."""
        samples = [
            'There is a 30% chance of rain.',
            'Rain is more likely than snow.',
            'A and B are independent.',
            'Given that it is cloudy, rain is likely.',
            'The expected value of X is five.',
            'A is twice as likely as B.',
        ]
        for s in samples:
            f = encode_probability(s)
            assert encode_probability(decode_probability(f)) == f
        assert encode_probability(samples[0]) == 'probability(Raining) = 3/10'
        with pytest.raises(ValueError, match='percentage outside'):
            encode_probability('There is a 101% chance of rain.')

    def test_noncanonical_claim(self: Self) -> None:
        """Locate a quoted claim whose fraction needs simplification."""
        source = (
            'ontology: Events\nversion: 1\nclaims:\n  bad: probability(Raining) = 2/4'
        )
        error = cli_error('check', '-', source=source)
        assert '<stdin>:4:3: E001 line 4: use the canonical claim expression' in error

    def test_probability_cli(self: Self) -> None:
        """Preserve exact fractions across all three translation commands."""
        sentence = 'There is a 30% chance of rain.'
        formula = 'probability(Raining) = 3/10'
        english = 'The probability of rain is 3/10.'
        assert cli_output('probability', 'encode', sentence).strip() == formula
        assert cli_output('probability', 'decode', formula).strip() == english
        report = invoke_json(dict, 'probability', 'roundtrip', sentence)
        assert report == dict(formula=formula, english=english, verified=True)
        assert 'outside controlled' in cli_error('probability', 'encode', 'unknown()')
        assert 'outside reversible' in cli_error('probability', 'decode', 'unknown()')


# !SECTION
