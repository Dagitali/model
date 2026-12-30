"""
:mod:`tests.integration.ontology.test_i_vocabulary` module.

Check multilingual terms across parsing and serialization.
"""

import json
from typing import Self

from modellang_core import dump_ir, parse, serialize
from modellang_core.natural_language.lexicon import dictionary
from tests import EXAMPLES

# SECTION: TESTS


class TestVocabulary:
    """Check multilingual terms across parsing and serialization."""

    def test_dictionary_identity(self: Self) -> None:
        """Preserve term IDs, sources, and argument order on round trips."""
        path = EXAMPLES / 'language/mice.model'
        lex = dictionary(path, 'en')
        for word in ('mouse', 'house mouse', 'MICE'):
            assert lex.resolve(word, 'class') == 'Mouse'
        assert lex.label('Mouse', 'class') == 'mouse'
        assert lex.resolve('chases', 'formula predicate') == 'Chases'
        assert dictionary(path, 'es').resolve('ratones', 'class') == 'Mouse'
        source = path.read_text(encoding='utf8')
        program = parse(source)
        data = json.loads(dump_ir(program))
        assert dump_ir(parse(serialize(program))) == dump_ir(program)
        assert data['term_metadata']['Animals.Mouse'] == {
            'source': 'MODEL animal vocabulary, entry 001',
            'inflections': {'en': {'plural': 'mice'}},
        }
        assert data['predicate_types']['Animals.Chases'] == [
            'Animals.Cat',
            'Animals.Mouse',
        ]
        assert data['uris']['Animals.Chases'] == 'urn:example:animals:Chases'
        renamed = source.replace('label: mouse', 'label: field mouse')
        assert json.loads(dump_ir(parse(renamed)))['uris'] == data['uris']
        assert data['uris']['Animals.Mouse'] == 'urn:example:animals:001'
        assert not any(data[key] for key in ('facts', 'rules', 'formulas'))


# !SECTION
