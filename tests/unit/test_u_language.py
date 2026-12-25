"""
:mod:`tests.unit.test_u_language` module.

Test canonical Unicode and whitespace in vocabulary labels.
"""

from collections.abc import Callable
from typing import Self

from modellang_core import language

# SECTION: TESTS


class TestVocabularyNormalization:
    """Exercise vocabulary normalization."""

    def test_unicode_spacing(self: Self) -> None:
        """Normalize decomposed accents and internal whitespace."""
        clean: Callable[[str], str] = language.clean
        assert clean('  cafe\u0301\t con\nleche ') == 'café con leche'


# !SECTION
