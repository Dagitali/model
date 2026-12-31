"""
:mod:`tests.integration.ontology.test_i_labels` module.

Index only eligible terms from resolved dictionaries.
"""

from typing import Self

from modellang_core import parse
from modellang_core.language.records import Facts
from modellang_core.ontology.labels import dictionary_terms

# SECTION: TESTS


class TestLabels:
    """Index only eligible terms from resolved dictionaries."""

    def test_dictionary_scope(self: Self) -> None:
        """Collapse repeated imports and exclude ordinary assertion files."""
        source = (
            'ontology: Biology\nversion: 1\nclasses:\n  - Cell\n'
            'vocabulary:\n  Cell:\n    en: cell | cells\n'
        )
        dictionary = parse(source)[1]
        theory = parse(source + 'facts:\n  - Neuron is_a Cell\n')[1]
        assert isinstance(dictionary, Facts) and isinstance(theory, Facts)
        terms = set(
            dictionary_terms(
                {'z': dictionary.module, 'b': dictionary.module},
            ),
        )
        assert {ref for _, word, ref in terms if word == 'cell'} == {'b.Cell'}
        assert ('class', 'Biology.cell', 'b.Cell') in terms
        assert ('class', 'z.cells', 'z.Cell') in terms
        assert not list(dictionary_terms({'t': theory.module}))


# !SECTION
