"""
:mod:`tests.unit.interop.test_u_structured` module.

Validate column mappings and result boundaries.
"""

import json
from typing import Self

import pytest

from modellang_core.interop.structured import import_data
from modellang_core.language.validation import checked

# SECTION: CONSTANTS


SPEC = {
    'ontology': 'Roster',
    'source': 'urn:roster',
    'subject': 'id',
    'class': 'Member',
    'columns': {'active': {'membership': 'Active'}},
}
MAPPING = json.dumps(SPEC)


# !SECTION


# SECTION: TESTS


class TestStructured:
    """Check typed conversion before emitting an ontology."""

    @pytest.mark.parametrize(
        ('fmt', 'text', 'error'),
        [
            ('tsv', '', 'unknown structured'),
            ('csv', 'id,id\na,b', 'unique'),
            ('csv', 'id,other\na,b', 'unknown mapped'),
            ('csv', 'id,active\nA', 'row 1'),
            ('csv', 'id,active\n"abc', 'CSV line'),
            ('csv', 'id,active\nA,true\nA,false', 'row 2.*row 1'),
            ('csv', 'id,active\nA,null', 'column active'),
            ('sparql', '{}', 'invalid sparql'),
            ('json', '[]', 'empty result'),
            ('json', '{}', 'invalid json'),
            ('json', '[1]', 'row 1'),
            ('json', '[{"id":"A","id":"B"}]', 'duplicate'),
            ('json', '[{"id":"Key_1"}]', 'reserved'),
            ('json', '[{"id":"bad name"}]', 'identifier'),
            ('json', '[{"id":-1}]', 'nonnegative'),
            ('json', '[{"active":true}]', 'column id'),
            ('sql', '{"columns":["id","active"],"rows":[[1,2]]}', 'Boolean'),
            (
                'sparql',
                '{"head":{"vars":["id"]},"results":{"bindings":[{"other":{}}]}}',
                'binding',
            ),
        ],
    )
    def test_invalid(
        self: Self,
        fmt: str,
        text: str,
        error: str,
    ) -> None:
        """
        Reject ambiguous schemas and invalid values.

        Parameters
        ----------
        fmt : str
            Input format.
        text : str
            Result set.
        error : str
            Diagnostic pattern.
        """
        with pytest.raises(ValueError, match=error):
            import_data(text, fmt, MAPPING)

    @pytest.mark.parametrize(
        'spec',
        [
            {},
            SPEC | {'columns': []},
            SPEC | {'source': 'relative'},
            SPEC | {'columns': {'bad\nname': {'membership': 'Active'}}},
            SPEC | {'columns': {'active': {'attribute': 'active', 'type': 'Unknown'}}},
        ],
    )
    def test_mapping(
        self: Self,
        spec: dict[str, object],
    ) -> None:
        """
        Reject unsafe or incomplete mappings.

        Parameters
        ----------
        spec : dict
            Malformed declaration.
        """
        with pytest.raises(ValueError):
            import_data('[{"id":1}]', 'json', json.dumps(spec))

    @pytest.mark.parametrize(
        ('fmt', 'value', 'error'),
        [
            ('json', -1, 'expected Natural'),
            ('sparql', {'type': 'uri', 'value': 'urn:zero'}, 'expected Natural'),
            (
                'sparql',
                {
                    'type': 'literal',
                    'value': '0',
                    'datatype': 'http://www.w3.org/2001/XMLSchema#positiveInteger',
                },
                'expected positiveInteger',
            ),
        ],
    )
    def test_numeric_constraints(
        self: Self,
        fmt: str,
        value: object,
        error: str,
    ) -> None:
        """
        Check both the declared range and the source datatype.

        Parameters
        ----------
        fmt : str
            Input format.
        value : object
            Invalid numeric cell.
        error : str
            Expected type diagnostic.
        """
        spec = SPEC | {'columns': {'age': {'attribute': 'age', 'type': 'Natural'}}}
        if fmt == 'sparql':
            row = {'id': {'type': 'literal', 'value': 'Ada'}, 'age': value}
            data = json.dumps(
                {'head': {'vars': ['id', 'age']}, 'results': {'bindings': [row]}},
            )
        else:
            data = json.dumps([{'id': 'Ada', 'age': value}])
        with pytest.raises(ValueError, match=f'row 1, column age: {error}'):
            import_data(data, fmt, json.dumps(spec))

    def test_signed_evidence(self: Self) -> None:
        """Forbid attaching negative evidence to a positive statement."""
        source = import_data('id,active\nA,false', 'csv', MAPPING)
        with pytest.raises(ValueError, match='asserted fact'):
            checked(source.replace('statement: ¬A', 'statement: A'), None)

    def test_sparql(self: Self) -> None:
        """Preserve resource identity and check explicit literal types."""
        row = {
            'id': {'type': 'uri', 'value': 'urn:example:A'},
            'active': {
                'type': 'literal',
                'value': '1',
                'datatype': 'http://www.w3.org/2001/XMLSchema#boolean',
            },
        }
        data = {'head': {'vars': ['id', 'active']}, 'results': {'bindings': [row]}}
        source = import_data(json.dumps(data), 'sparql', MAPPING)
        assert '<urn:example:A>' in source and ' is_a Active' in source
        row['active']['datatype'] = 'http://www.w3.org/2001/XMLSchema#integer'
        with pytest.raises(ValueError, match='column active: incompatible datatype'):
            import_data(json.dumps(data), 'sparql', MAPPING)

    @pytest.mark.parametrize('row', [{}, {'id': {'type': 'bnode', 'value': 'A'}}])
    def test_sparql_subject(
        self: Self,
        row: dict[str, object],
    ) -> None:
        """
        Require a stable subject even if other variables are unbound.

        Parameters
        ----------
        row : dict
            Binding without a usable key.
        """
        data = {'head': {'vars': ['id', 'active']}, 'results': {'bindings': [row]}}
        with pytest.raises(ValueError, match='row 1, column id: expected bound'):
            import_data(json.dumps(data), 'sparql', MAPPING)

    def test_sparse(self: Self) -> None:
        """Allow unobserved optional fields without inventing premises."""
        source = import_data('[{"id":0}]', 'json', MAPPING)
        assert 'Key_0 is_a Member' in source and ' is_a Active' not in source


# !SECTION
