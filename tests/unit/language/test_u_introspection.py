"""
:mod:`tests.unit.language.test_u_introspection` module.

Check the installed grammar and Boolean operator metadata.
"""

from typing import Self

import pytest

from modellang_core.language.introspection import grammar, operators, productions
from modellang_core.logic.formulas import Parser
from tests import ROOT

# SECTION: TESTS


class TestIntrospection:
    """Detect drift from the reference grammar and parser."""

    def test_grammar(self: Self) -> None:
        """Export the canonical source grammar and reject unknown headers."""
        assert grammar() == (ROOT / 'spec/model.ebnf').read_text(encoding='utf8')
        assert 'version = "0.1.0" ;' in grammar('0.1.0')
        assert 'implication' in productions()
        with pytest.raises(ValueError, match='unsupported header'):
            grammar('99')

    def test_operators(self: Self) -> None:
        """Resolve every Boolean alias to the same signature."""
        for record in operators():
            for alias in record['aliases']:
                assert Parser.operators[alias] == record['symbol']
                assert operators(alias) == [record]
        with pytest.raises(ValueError, match='unknown'):
            operators('invalid')


# !SECTION
