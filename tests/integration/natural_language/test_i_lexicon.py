"""
:mod:`tests.integration.natural_language.test_i_lexicon` module.

Check dictionary loading from controlled language files.
"""

from typing import Self

import pytest

from modellang_core.natural_language.lexicon import dictionary
from tests import EXAMPLES
from tests.support.workspace import WorkspaceSuite

# SECTION: TESTS


class TestDictionaryFiles(WorkspaceSuite):
    """Validate dictionary contents before interpreting sentences."""

    def test_dictionary_cannot_add_premises(self: Self) -> None:
        """Prevent dictionaries from supplying premises."""
        p = self.root / 'v.model'
        p.write_text(
            (EXAMPLES / 'language/campus.model').read_text(encoding='utf8')
            + '\ninstances:\n  Jose: Employee',
            encoding='utf8',
        )
        with pytest.raises(ValueError, match='declarations'):
            dictionary(p, 'en')

    def test_dictionary_without_labels(self: Self) -> None:
        """Reject a declaration-only file without vocabulary labels."""
        path = self.root / 'empty.model'
        path.write_text('ontology: Empty\nversion: 1\n', encoding='utf-8')
        with pytest.raises(ValueError, match='expected a vocabulary file'):
            dictionary(path, 'en')


# !SECTION
