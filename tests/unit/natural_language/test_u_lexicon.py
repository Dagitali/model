"""
:mod:`tests.unit.natural_language.test_u_lexicon` module.

Check multilingual label lookup and vocabulary normalization.
"""

from typing import Self

import pytest

from modellang_core.natural_language.lexicon import dictionary

# SECTION: TESTS


class TestVocabularyNormalization:
    """Exercise vocabulary normalization."""

    def test_lookup_miss(self: Self) -> None:
        """Keep unknown labels out of the vocabulary index."""
        lex = dictionary(None, 'en')
        keys = set(lex.index)
        with pytest.raises(ValueError, match='unknown en class'):
            lex.resolve('unlisted category', 'class')
        assert set(lex.index) == keys

    def test_missing_label(self: Self) -> None:
        """Allow a proper name but reject an untranslated class."""
        lex = dictionary(None, 'es')
        assert lex.label('Alice', 'individual') == 'Alice'
        with pytest.raises(ValueError, match='missing es label'):
            lex.label('Unlisted', 'class')

    def test_unicode_spacing(self: Self) -> None:
        """Normalize decomposed accents and internal whitespace."""
        lex = dictionary(None, 'es')
        assert lex.resolve('  un\t recta\u0301ngulo ', 'class') == 'Rectangle'

    def test_unsupported_language(self: Self) -> None:
        """Reject grammar codes outside the supported pair."""
        with pytest.raises(ValueError, match='supported grammars'):
            dictionary(None, 'fr')


# !SECTION
