"""
:mod:`tests.unit.test_u_language` module.

Test canonical Unicode and whitespace in vocabulary labels.
"""

from typing import Self

import pytest

from modellang_core import language

# SECTION: TESTS


class TestVocabularyNormalization:
    """Exercise vocabulary normalization."""

    def test_lookup_miss(self: Self) -> None:
        """Keep unknown labels out of the vocabulary index."""
        lex = language.dictionary(None, 'en')
        keys = set(lex.index)
        with pytest.raises(ValueError, match='unknown en class'):
            lex.resolve('unlisted category', 'class')
        assert set(lex.index) == keys

    def test_missing_label(self: Self) -> None:
        """Allow a proper name but reject an untranslated class."""
        lex = language.dictionary(None, 'es')
        assert lex.label('Alice', 'individual') == 'Alice'
        with pytest.raises(ValueError, match='missing es label'):
            lex.label('Unlisted', 'class')

    def test_unicode_spacing(self: Self) -> None:
        """Normalize decomposed accents and internal whitespace."""
        assert language.clean('  cafe\u0301\t con\nleche ') == 'café con leche'

    def test_unsupported_language(self: Self) -> None:
        """Reject grammar codes outside the supported pair."""
        with pytest.raises(ValueError, match='supported grammars'):
            language.dictionary(None, 'fr')


# !SECTION
