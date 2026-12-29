"""
:mod:`tests.unit.test_u_vocabulary` module.

Check label and dictionary validation independently of translation.
"""

from typing import Self

import pytest

from modellang_core import vocabulary

# SECTION: TESTS


class TestVocabulary:
    """Keep localized lookup and validation consistent."""

    def test_dictionary(self: Self) -> None:
        """Reject non-declaration blocks before attempting to load imports."""
        with pytest.raises(ValueError, match='line 3: dictionary files contain'):
            vocabulary.validate_dictionary(
                'ontology: T\nversion: 1\nimports:\n  a: x.model',
            )

    def test_normalization(self: Self) -> None:
        """Normalize accents and strip articles only for class labels."""
        assert vocabulary.clean('  cafe\u0301\t con\nleche ') == 'café con leche'
        label = '  UN   tria\u0301ngulo '
        assert vocabulary.key(label, 'es', 'class') == 'triángulo'
        assert vocabulary.key(label, 'es', 'individual') == 'un triángulo'


# !SECTION
