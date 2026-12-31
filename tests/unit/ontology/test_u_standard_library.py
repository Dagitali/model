"""
:mod:`tests.unit.ontology.test_u_standard_library` module.

Compare dictionary views with the actual symbols bound by standard imports.
"""

from typing import Self

import pytest

from modellang_core.language.loading import load
from modellang_core.ontology import STD
from modellang_core.ontology.standard_library import (
    STANDARD_LEVELS,
    search,
    standard_terms,
)

# SECTION: TESTS


class TestStandardLibrary:
    """Keep searchable terms and their source locations synchronized."""

    @pytest.mark.parametrize('name', sorted(STANDARD_LEVELS))
    def test_declarations(
        self: Self,
        name: str,
    ) -> None:
        """
        Match every declaration to the loader and the original source.

        Parameters
        ----------
        name : str
            Exact standard import name.
        """
        path = STD / (name[4:] + '.model')
        source = path.read_text(encoding='utf8')
        module, _ = load(source, path)
        terms = search(module=name)
        assert [t.symbol for t in terms] == sorted(module.symbols)
        lines = source.splitlines()
        for term in terms:
            assert term.name == f'{module.namespace}.{term.symbol}'
            assert term.module == name
            assert search(term.name, module=name, define=True) == [term]
            assert term.kind == module.symbols[term.symbol]
            assert term.path == str(path)
            start = term.line - 1
            assert term.symbol in lines[start]
            definition = term.declaration.splitlines()
            assert lines[start : start + len(definition)] == definition
            if term.symbol in module.declaration_lines:
                assert term.line == module.declaration_lines[term.symbol]

    def test_generated_view(self: Self) -> None:
        """Reflect source edits without updating a second list of terms."""
        path = STD / 'geometry.model'
        source = path.read_text(encoding='utf8').replace('Rectangle', 'Oblong')
        terms = {term.symbol: term for term in standard_terms(path, source)}
        assert 'Rectangle' not in terms
        assert terms['Oblong'].declaration.strip() == 'Oblong'
        assert terms['sides'].declaration.endswith('range: PositiveInteger')

    def test_membership(self: Self) -> None:
        """Link an implicit individual to its first membership only."""
        (term,) = search('std.si.Meter', define=True)
        assert term.declaration.strip().startswith('- Meter is_a BaseUnit')

    def test_search(self: Self) -> None:
        """Search human spellings and reject ambiguous exact matches."""
        assert [t.name for t in search('cardiac muscle')] == [
            'StdBiology.CardiacMuscleCell',
        ]
        assert (
            search('PART OF', module='std.biology', define=True)[0].symbol == 'part_of'
        )
        with pytest.raises(ValueError, match='StdAlgebra.square, StdGeometry.Square'):
            search('square', define=True)
        with pytest.raises(ValueError, match='unknown standard module'):
            search(module='../geometry')
        with pytest.raises(ValueError, match='unknown standard term'):
            search('not a declaration', define=True)
        with pytest.raises(ValueError, match='supply a term'):
            search(define=True)


# !SECTION
