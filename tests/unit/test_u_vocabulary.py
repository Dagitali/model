"""
:mod:`tests.unit.test_u_vocabulary` module.

Check label and dictionary validation independently of translation.
"""

from typing import Self

import pytest

from modellang_core import parse, vocabulary
from modellang_core.syntax import Facts

# SECTION: TESTS


class TestVocabulary:
    """Keep localized lookup and validation consistent."""

    @pytest.mark.parametrize(
        'section',
        [
            'imports:\n  a: x.model',
            'facts:\n  - Jerry is_a Mouse',
            'rules:\n  size: ?x is_a Mouse ⇒ ?x is_a Small',
            'axioms:\n  size: ∀ ?x. Mouse(?x) ⇒ Small(?x)',
        ],
    )
    def test_dictionary(
        self: Self,
        section: str,
    ) -> None:
        """
        Reject premises and imports before linking the dictionary.

        Parameters
        ----------
        section : str
            Forbidden section following the two header lines.
        """
        with pytest.raises(ValueError, match='line 3: dictionary files contain'):
            vocabulary.validate_dictionary('ontology: T\nversion: 1\n' + section)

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
            vocabulary.dictionary_terms(
                {'z': dictionary.module, 'b': dictionary.module},
            ),
        )
        assert {ref for _, word, ref in terms if word == 'cell'} == {'b.Cell'}
        assert ('class', 'Biology.cell', 'b.Cell') in terms
        assert ('class', 'z.cells', 'z.Cell') in terms
        assert not list(vocabulary.dictionary_terms({'t': theory.module}))

    @pytest.mark.parametrize(
        ('entry', 'reason'),
        [
            ('source: Worksheet', 'at least one language'),
            ('en:\n      aliases: rodent', 'preferred label'),
            ('en:\n      label: mouse\n      rule: small', 'unknown vocabulary field'),
            ('en:\n      label: mouse\n      aliases: Mouse', 'duplicate synonym'),
            (
                'en:\n      label: mouse\n      inflections:\n        bad tag: mice',
                'invalid inflection name',
            ),
            (
                'en:\n      label: mouse\n      inflections:\n        plural: MOUSE',
                'duplicate synonym',
            ),
        ],
    )
    def test_invalid_term(
        self: Self,
        entry: str,
        reason: str,
    ) -> None:
        """
        Reject malformed term metadata before indexing spellings.

        Parameters
        ----------
        entry : str
            Fields for a declared class.
        reason : str
            Expected diagnostic fragment.
        """
        source = 'ontology: Test\nversion: 1\nclasses:\n  - Mouse\nvocabulary:\n  Mouse:\n    '
        with pytest.raises(ValueError, match=reason):
            parse(source + entry)

    def test_normalization(self: Self) -> None:
        """Normalize accents and strip articles only for class labels."""
        assert vocabulary.clean('  cafe\u0301\t con\nleche ') == 'café con leche'
        label = '  UN   tria\u0301ngulo '
        assert vocabulary.key(label, 'es', 'class') == 'triángulo'
        assert vocabulary.key(label, 'es', 'individual') == 'un triángulo'


# !SECTION
