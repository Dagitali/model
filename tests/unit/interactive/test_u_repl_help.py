"""
:mod:`tests.unit.interactive.test_u_repl_help` module.

Test normalization of interactive help topics.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.interactive import repl_help

# SECTION: TESTS


class TestHelpTopics:
    """Exercise help topics."""

    def test_colon_prefix(self: Self) -> None:
        """Resolve command-prefixed and plain help topics consistently."""
        lookup: Callable[[str], str] = repl_help.lookup
        help_text = lookup('negation')
        for status in ('PROVED', 'DISPROVED', 'UNKNOWN', 'INCONCLUSIVE'):
            assert f'# {status} ' in help_text
        assert lookup(' :negation ') == help_text


# !SECTION
