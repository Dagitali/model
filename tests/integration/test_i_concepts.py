"""
:mod:`tests.integration.test_i_concepts` module.

Test class descriptions across MODEL interfaces.

Notes
-----
Distinguish necessary and sufficient conditions and detect inheritance
conflicts.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import Database, close, dump_ir, parse, serialize
from modellang_core.concept_language import decode, encode, reasons
from modellang_core.editor import Doc, Workspace
from modellang_core.language import validate_program
from modellang_core.logic import Proof
from tests.support.cli import invoke
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = Path('examples/concepts')
G = (ROOT / 'geometry.model').read_text()
C = (ROOT / 'classification.model').read_text()
P = (ROOT / 'components.model').read_text()
BAD = G + 'facts:\n  - ABCD has_a sides 3\n'


# !SECTION


# SECTION: FUNCTIONS


def closure(s: str) -> Proof:
    """
    Compute the closure of the supplied concept declarations.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    dict
        Proof records keyed by derived fact.
    """
    _, facts, rules, _ = parse(s)
    return close(facts, rules)[0]


# !SECTION


# SECTION: TESTS


class TestConcepts:
    """Exercise class descriptions across MODEL interfaces."""

    def test_proofs(self: Self) -> None:
        """Check proofs from class descriptions."""
        for s, count in [(G, 3), (C, 4), (P, 1)]:
            code, out, err = invoke('prove', '-', source=s)
            assert code == 0, err
            assert out.count('PROVED goal') == count

    def test_necessary(self: Self) -> None:
        """Apply necessary conditions."""
        s = (
            G.replace('ABCD: Square', 'ABCD: Polygon')
            + 'facts:\n  - ABCD has_a sides 4\n'
        )
        assert ('isa', 'Geometry.ABCD', 'Geometry.Quadrilateral') not in closure(s)

    def test_sufficient(self: Self) -> None:
        """Apply sufficient conditions."""
        facts = closure(C)
        assert ('isa', 'Classification.Frame', 'Classification.Quadrilateral') in facts
        assert ('isa', 'Classification.Frame', 'Classification.Square') not in facts
        assert ('isa', 'Classification.Tile', 'Classification.Rhombus') in facts
        assert ('isa', 'Classification.Tile', 'Classification.Square') not in closure(
            C.replace('    iff: true\n    equivalent_to', '    equivalent_to'),
        )

    def test_equivalence(self: Self) -> None:
        """Verify both directions of an equivalence."""
        facts = closure(C.replace('Tile: Rectangle', 'Tile: RegularQuadrilateral'))
        assert ('isa', 'Classification.Tile', 'Classification.Rectangle') in facts
        assert ('isa', 'Classification.Tile', 'Classification.Symmetric') in facts

    def test_disjoint(self: Self) -> None:
        """Enforce disjoint class membership."""
        with pytest.raises(ValueError, match='disjoint'):
            validate_program(parse(G + 'facts:\n  - ABCD instance_of Triangle\n'))

    def test_conflict(self: Self) -> None:
        """Report conflicting class claims."""
        code, _, err = invoke('check', '-', source=BAD)
        assert code == 2
        for part in (
            'CONTRADICTION',
            'Square',
            'Quadrilateral',
            'sides 3',
            'sides 4',
            'Asserted',
        ):
            assert part in err

    def test_multiple_inheritance_conflict(self: Self) -> None:
        """Detect incompatible inherited conditions."""
        with pytest.raises(ValueError, match='CONTRADICTION'):
            validate_program(
                parse(
                    G.replace('    disjoint_with: Quadrilateral', '').replace(
                        'is: Rectangle',
                        'is: [Rectangle, Triangle]',
                    ),
                ),
            )

    def test_parts(self: Self) -> None:
        """Check relationships between parts and classes."""
        facts = closure(P.replace('prove:', '  - Battery depends_on Hub\nprove:'))
        assert ('Components.part_of', 'Components.Hub', 'Components.Bicycle') in facts
        assert (
            'Components.depends_on',
            'Components.Controller',
            'Components.Hub',
        ) not in facts
        assert (
            'Components.part_of',
            'Components.Bicycle',
            'Components.Hub',
        ) not in facts

    def test_english(self: Self) -> None:
        """Translate class descriptions into English."""
        s = encode((ROOT / 'classes.txt').read_text(), 'Shapes')
        assert 'Shapes.ABCD is a Shapes.Quadrilateral because' in reasons(s)
        assert 'Every Square is a Rectangle.' in decode(s)
        assert invoke('roundtrip', '-', source=s)[0] == 0

    def test_roundtrip(self: Self) -> None:
        """Preserve meaning through a translation round trip."""
        for s in (G, C, P):
            assert dump_ir(parse(encode(decode(s), parse(s)[0]))) == dump_ir(parse(s))
            assert dump_ir(parse(s)) == dump_ir(parse(serialize(parse(s))))

    def test_loss_prevention(self: Self) -> None:
        """Reject translations that would lose conditions."""
        with pytest.raises(ValueError, match='outside concept English'):
            decode(G + 'axioms:\n  test: Square(ABCD)\n')
        with pytest.raises(ValueError):
            encode('Maybe every square is a rectangle.')
        with pytest.raises(ValueError):
            decode('ontology: Legacy')

    def test_db(self: Self) -> None:
        """Preserve class definitions in storage."""
        with Database(':memory:') as db:
            db.load(G)
            with pytest.raises(ValueError, match='CONTRADICTION'):
                db.load(BAD)
            assert len(db.history()) == 1
            assert db.query('SELECT ?x FROM Geometry WHERE ?x instance_of Polygon')[
                'rows'
            ] == [['Geometry.ABCD']]
            assert db.why('Geometry', 'ABCD has_a sides 4')[-1]['atom'][-1] == '4'

    def test_imports(self: Self) -> None:
        """Resolve imported concepts."""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'geometry.model').write_text(G)
            source = """ontology: Entry
version: 1
imports:
  geo: geometry.model
classes:
  Tile:
    is: geo.Square
instances:
  Blue: Tile
prove:
  - Blue has_a geo.sides 4
"""
            assert 'Geometry.sides 4' in reasons(source, root / 'entry.model')

    @pytest.mark.parametrize(
        's',
        [
            G.replace('version: 1', compatibility_header(16)),
            G.replace('is: Polygon', 'is: Missing'),
            G.replace('is: Rectangle', 'is: [Rectangle, Rectangle]'),
            G.replace('sides: 4', 'sides: false'),
            G.replace('has:', 'iff: true\n    has:'),
            G.replace('is: Rectangle', 'iss: Rectangle'),
            G.replace('sides: Natural', 'sides: Text'),
        ],
    )
    def test_rejections(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject invalid class descriptions.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(s)

    def test_editor(self: Self) -> None:
        """Inspect concept diagnostics in the editor."""
        doc = Doc((ROOT / 'geometry.model').resolve(), G)
        assert doc.diagnostics() == []
        assert len(doc.proofs()) == 3
        assert 'where' not in doc.symbols
        assert doc.symbols['sides'][0] == 'attributes'
        items = Workspace().complete(doc, dict(line=5, character=4))
        assert 'disjoint_with' in {i['label'] for i in items}


# !SECTION
