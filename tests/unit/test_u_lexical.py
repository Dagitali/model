"""
:mod:`tests.unit.test_u_lexical` module.

Check identifier, reference, and term boundaries across source grammars.
"""

import re
from typing import Self

import pytest

from modellang_core import source_syntax
from modellang_core.lexical import (
    HORN_TERM,
    ID,
    NATURAL,
    POSITIVE,
    REF,
    SOURCE_TERM,
    VARIABLE,
)
from modellang_core.logic import horn
from tests.support.cli import invoke_json

# SECTION: TESTS


class TestIdentifiers:
    """Distinguish identifiers from terms and qualified references."""

    def test_identifiers(self: Self) -> None:
        """Allow digits after the first character and preserve underscores."""
        assert all(re.fullmatch(ID, name) for name in ('x', '_', '_x2', 'X_1'))
        assert not any(re.fullmatch(ID, name) for name in ('', '2x', '?x', 'A.x'))

    @pytest.mark.parametrize('term', ['?alias.Item', 'A.B.C', '01', 'A..B', '?7'])
    def test_invalid_term_location(
        self: Self,
        term: str,
    ) -> None:
        """
        Preserve the diagnostic at the start of a malformed fact.

        Parameters
        ----------
        term : str
            Invalid subject in a native source file.
        """
        source = f'ontology: T\nversion: 1\nfacts:\n  - {term} is_a Shape\n'
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert (error['code'], error['line'], error['column']) == ('E001', 4, 5)
        assert f"invalid atom '{term} is_a Shape'" in error['message']

    def test_patterns(self: Self) -> None:
        """Keep embedded patterns free of positional capture groups."""
        for pattern in (ID, REF, VARIABLE, NATURAL, POSITIVE, HORN_TERM, SOURCE_TERM):
            assert re.compile(pattern).groups == 0

    def test_qualified_reference(self: Self) -> None:
        """Accept one alias in source terms and keep Horn terms local."""
        assert re.fullmatch(REF, 'M_1.Item')
        assert not re.fullmatch(REF, 'M.Sub.Item')
        assert not re.fullmatch(REF, '?M.Item')
        assert source_syntax.parse_atom('M_1.Item is a M_1.Shape') == (
            'isa',
            'M_1.Item',
            'M_1.Shape',
        )
        with pytest.raises(ValueError, match='invalid atom'):
            horn.parse_atom('M_1.Item is a Shape')

    def test_terms(self: Self) -> None:
        """Accept unqualified variables and canonical natural numbers."""
        for pattern in (HORN_TERM, SOURCE_TERM):
            assert all(re.fullmatch(pattern, s) for s in ('X_1', '?_n', '0', '42'))
            assert not any(re.fullmatch(pattern, s) for s in ('?x.y', '00', '-1', '?1'))
        assert not re.fullmatch(POSITIVE, '0')


# !SECTION
