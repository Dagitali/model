"""
:mod:`tests.integration.test_i_concepts` module.

Test class descriptions across MODEL interfaces.

Notes
-----
Distinguish necessary and sufficient conditions and detect inheritance
conflicts.
"""

from typing import Self

import pytest

from modellang_core import Database, close, dump_ir, parse, serialize
from modellang_core.concept_language import decode, encode, reasons
from modellang_core.editor import Doc, Workspace
from modellang_core.language import validate_program
from modellang_core.logic import Proof
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import InvalidParseSuite
from tests.support.headers import compatibility_header
from tests.support.workspace import ModuleSuite

# SECTION: CONSTANTS


ROOT = EXAMPLES / 'concepts'
GEOMETRY = (ROOT / 'geometry.model').read_text(encoding='utf-8')
CLASSIFICATION = (ROOT / 'classification.model').read_text(encoding='utf-8')
COMPONENTS = (ROOT / 'components.model').read_text(encoding='utf-8')
BAD = GEOMETRY + 'facts:\n  - ABCD has_a sides 3\n'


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
        for s, count in [(GEOMETRY, 3), (CLASSIFICATION, 4), (COMPONENTS, 1)]:
            out = cli_output('prove', '-', source=s)
            assert out.count('PROVED goal') == count

    def test_necessary(self: Self) -> None:
        """Apply necessary conditions."""
        s = (
            GEOMETRY.replace('ABCD: Square', 'ABCD: Polygon')
            + 'facts:\n  - ABCD has_a sides 4\n'
        )
        assert ('isa', 'Geometry.ABCD', 'Geometry.Quadrilateral') not in closure(s)

    def test_sufficient(self: Self) -> None:
        """Apply sufficient conditions."""
        facts = closure(CLASSIFICATION)
        assert ('isa', 'Classification.Frame', 'Classification.Quadrilateral') in facts
        assert ('isa', 'Classification.Frame', 'Classification.Square') not in facts
        assert ('isa', 'Classification.Tile', 'Classification.Rhombus') in facts
        assert ('isa', 'Classification.Tile', 'Classification.Square') not in closure(
            CLASSIFICATION.replace(
                '    iff: true\n    equivalent_to',
                '    equivalent_to',
            ),
        )

    def test_equivalence(self: Self) -> None:
        """Verify both directions of an equivalence."""
        facts = closure(
            CLASSIFICATION.replace('Tile: Rectangle', 'Tile: RegularQuadrilateral'),
        )
        assert ('isa', 'Classification.Tile', 'Classification.Rectangle') in facts
        assert ('isa', 'Classification.Tile', 'Classification.Symmetric') in facts

    def test_disjoint(self: Self) -> None:
        """Enforce disjoint class membership."""
        source = GEOMETRY + 'facts:\n  - ABCD instance_of Triangle\n'
        with pytest.raises(ValueError, match='disjoint'):
            validate_program(parse(source))

    def test_conflict(self: Self) -> None:
        """Report conflicting class claims."""
        err = cli_error('check', '-', source=BAD)
        for part in ('CONTRADICTION', 'Square', 'Quadrilateral', 'Asserted'):
            assert part in err
        assert 'sides 3' in err and 'sides 4' in err

    def test_multiple_inheritance_conflict(self: Self) -> None:
        """Detect incompatible inherited conditions."""
        source = GEOMETRY.replace('    disjoint_with: Quadrilateral', '')
        source = source.replace('is: Rectangle', 'is: [Rectangle, Triangle]')
        with pytest.raises(ValueError, match='CONTRADICTION'):
            validate_program(parse(source))

    def test_parts(self: Self) -> None:
        """Check relationships between parts and classes."""
        source = COMPONENTS.replace('prove:', '  - Battery depends_on Hub\nprove:')
        facts = closure(source)
        hub, bicycle = 'Components.Hub', 'Components.Bicycle'
        assert ('Components.part_of', hub, bicycle) in facts
        assert ('Components.part_of', bicycle, hub) not in facts
        assert ('Components.depends_on', 'Components.Controller', hub) not in facts

    def test_english(self: Self) -> None:
        """Translate class descriptions into English."""
        s = encode((ROOT / 'classes.txt').read_text(encoding='utf-8'), 'Shapes')
        assert 'Shapes.ABCD is a Shapes.Quadrilateral because' in reasons(s)
        assert 'Every Square is a Rectangle.' in decode(s)
        cli_output('roundtrip', '-', source=s)

    def test_roundtrip(self: Self) -> None:
        """Preserve meaning through a translation round trip."""
        for source in (GEOMETRY, CLASSIFICATION, COMPONENTS):
            program = parse(source)
            expected = dump_ir(program)
            assert dump_ir(parse(encode(decode(source), program[0]))) == expected
            assert dump_ir(parse(serialize(program))) == expected

    def test_loss_prevention(self: Self) -> None:
        """Reject translations that would lose conditions."""
        with pytest.raises(ValueError, match='outside concept English: axioms'):
            decode(GEOMETRY + 'axioms:\n  test: Square(ABCD)\n')
        with pytest.raises(ValueError, match='relation signature'):
            decode(COMPONENTS.replace('part_of', 'contains'))
        with pytest.raises(ValueError, match='requires a typed ontology'):
            decode('ontology: Legacy')

    def test_missing_proof(self: Self) -> None:
        """Distinguish a missing goal from an unprovable one."""
        with pytest.raises(ValueError, match='expected a ground proof request'):
            reasons(encode('Every square is a rectangle.'))
        with pytest.raises(ValueError, match='no Horn derivation for Example.S'):
            reasons(encode('S is a square. Prove that S is a rectangle.'))

    def test_db(self: Self) -> None:
        """Preserve class definitions in storage."""
        with Database(':memory:') as db:
            db.load(GEOMETRY)
            with pytest.raises(ValueError, match='CONTRADICTION'):
                db.load(BAD)
            assert len(db.history()) == 1
            query = 'SELECT ?x FROM Geometry WHERE ?x instance_of Polygon'
            assert db.query(query)['rows'] == [['Geometry.ABCD']]
            atom = db.why('Geometry', 'ABCD has_a sides 4')[-1]['atom']
            assert isinstance(atom, (list, tuple)) and atom[-1] == '4'

    def test_editor(self: Self) -> None:
        """Inspect concept diagnostics in the editor."""
        doc = Doc((ROOT / 'geometry.model').resolve(), GEOMETRY)
        assert doc.diagnostics() == []
        assert len(doc.proofs()) == 3
        assert 'where' not in doc.symbols
        assert doc.symbols['sides'][0] == 'attributes'
        items = Workspace().complete(doc, dict(line=5, character=4))
        assert 'disjoint_with' in {i['label'] for i in items}


class TestConceptImports(ModuleSuite):
    """Resolve imported concepts in an isolated module workspace."""

    def test_imports(self: Self) -> None:
        """Resolve imported concepts."""
        (self.root / 'geometry.model').write_text(GEOMETRY, encoding='utf-8')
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
        assert 'Geometry.sides 4' in reasons(source, self.path)


@pytest.mark.parametrize(
    ('original', 'replacement', 'diagnostic'),
    [
        ('version: 1', compatibility_header(16), 'expected class name'),
        ('is: Polygon', 'is: Missing', 'expected class, found undeclared name'),
        ('is: Rectangle', 'is: [Rectangle, Rectangle]', 'list of distinct classes'),
        ('sides: 4', 'sides: false', 'expected Natural, found false'),
        ('has:', 'iff: true\n    has:', 'needs is or where conditions'),
        ('is: Rectangle', 'iss: Rectangle', 'unknown class field iss'),
        ('sides: Natural', 'sides: Text', 'expected a scalar type'),
    ],
)
class TestInvalidConcepts(InvalidParseSuite):
    """Reject invalid class descriptions."""

    example = GEOMETRY, ROOT / 'geometry.model'


# !SECTION
