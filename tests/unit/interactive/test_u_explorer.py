"""
:mod:`tests.unit.interactive.test_u_explorer` module.

Test graph projections and display labels for signed graph edges.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.interactive import explorer
from modellang_core.language.syntax import parse
from modellang_core.logic.horn import Atom
from tests import EXAMPLES

# SECTION: TESTS


class TestExplorerLabels:
    """Exercise explorer labels."""

    def test_parsed_formulas(self: Self) -> None:
        """Render lemma evidence without a copy of the original source."""
        path = EXAMPLES / 'search/logic.model'
        program = parse(path.read_text(encoding='utf-8'), path)
        graphs = [explorer.Graph(name) for name in ('Ontology', 'Inferences', 'Proofs')]
        explorer.project(program, 'Logic', graphs)
        lemma = graphs[2].nodes['Logic', 'lemma Logic.bird_animal']
        assert lemma['status'] == 'PROVED'
        assert 'Bird' in lemma['detail'] and 'Animal' in lemma['detail']

    def test_qualified_atom(self: Self) -> None:
        """Remove namespaces while retaining the polarity of a label."""
        short: Callable[[Atom], str] = explorer.short
        assert short(('¬isa', 'Shapes.Tile', 'Shapes.Circle')) == '¬Tile is a Circle'
        assert short(('¬Reading.reads', 'Reading.Alice', 'Reading.Intro')) == (
            '¬Alice has reads Intro'
        )
        assert short(('StdCategory.object_of', 'Diagram.X', 'Diagram.C')) == (
            'X is an object of C'
        )
        assert short(('¬StdCategory.object_of', 'Diagram.X', 'Diagram.C')) == (
            'X is not an object of C'
        )


# !SECTION
