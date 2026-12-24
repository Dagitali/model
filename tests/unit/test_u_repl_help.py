"""
:mod:`tests.unit.test_u_repl_help` module.

Test normalization of interactive help topics.
"""

from typing import Self

from modellang_core.repl_help import lookup

# SECTION: TESTS


class TestHelpTopics:
    """Exercise help topics."""

    def test_colon_prefix(self: Self) -> None:
        """Resolve command-prefixed and plain help topics consistently."""
        help_text = lookup('negation')
        assert 'DISPROVED' in help_text
        assert lookup(' :negation ') == help_text


# !SECTION
