"""
:mod:`tests.unit.reasoning.test_u_binding` module.

Bind temporary queries against request-local state.
"""

from typing import Self
from unittest.mock import patch

from modellang_core import v1
from modellang_core.language import validation
from modellang_core.reasoning.binding import bind, project
from tests import EXAMPLES

# SECTION: TESTS


class TestBinding:
    """Bind temporary queries against request-local state."""

    def test_projection(self: Self) -> None:
        """Use the same validated Horn index for each projection."""
        query = '?x where ?x is_a Square'
        source = (EXAMPLES / 'negation.model').read_text(encoding='utf8')
        with patch(
            'modellang_core.language.validation.close',
            wraps=validation.close,
        ) as close:
            assert v1.select(query, source=source)['rows'] == [['Tile']]
            close.assert_called_once()
            assert v1.infer('select', query, source=source)['rows'] == [['Tile']]
            assert close.call_count == 2

    def test_temporary_query(self: Self) -> None:
        """Project sorted distinct rows without changing the program."""
        source = (
            'ontology: Shapes\nversion: 1\ndeclarations: implicit\nfacts:\n'
            '  - Z is_a Square\n  - A is_a Square\n'
        )
        original = validation.prepare(source, None)
        bound, command = bind(source, 'select', '?x where ?x is_a Square', None)
        assert command[0] == 'select'
        assert project(*command[1], bound.index, bound.prover) == [('A',), ('Z',)]
        assert original.program[3] == []
        assert original.program[1] == bound.program[1]
        assert original.proof == bound.proof


# !SECTION
