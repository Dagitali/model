"""
:mod:`tests.integration.test_i_concepts` module.

Test class descriptions across MODEL interfaces.

Notes
-----
Distinguish necessary and sufficient conditions and detect inheritance
conflicts.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core import Database, close, dump_ir, language, parse, serialize
from modellang_core.concept_language import decode, encode, reasons
from modellang_core.logic.horn import Program
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import InvalidParseSuite
from tests.support.headers import compatibility_header
from tests.support.subtests import SubtestSuite
from tests.support.workspace import ModuleSuite

# SECTION: CONSTANTS


validate_program: Callable[[Program], None] = language.validate_program

CONCEPTS = EXAMPLES / 'concepts'
GEOMETRY = (CONCEPTS / 'geometry.model').read_text(encoding='utf-8')
CLASSIFICATION = (CONCEPTS / 'classification.model').read_text(encoding='utf-8')
COMPONENTS = (CONCEPTS / 'components.model').read_text(encoding='utf-8')
CONFLICT = GEOMETRY + 'facts:\n  - ABCD has_a sides 3\n'
ATTRIBUTE = 'attributes:\n  {}:\n    domain: Polygon\n    range: Natural\ninstances:'
POLYGON = (
    GEOMETRY.replace('ABCD: Square', 'ABCD: Polygon')
    + 'facts:\n  - ABCD has_a sides 4\n'
)
NECESSARY_ONLY = CLASSIFICATION.replace(
    '    iff: true\n    equivalent_to',
    '    equivalent_to',
)
EQUIVALENT = CLASSIFICATION.replace('Tile: Rectangle', 'Tile: RegularQuadrilateral')
TILE_CLASSES = 'Shape Quadrilateral Rectangle Rhombus'
SQUARE_CLASSES = TILE_CLASSES + ' Square RegularQuadrilateral Symmetric'


# !SECTION


# SECTION: TESTS


class TestConcepts(SubtestSuite):
    """Exercise class descriptions across MODEL interfaces."""

    def test_conflict(self: Self) -> None:
        """Report conflicting class claims."""
        err = cli_error('check', '-', source=CONFLICT)
        for part in ('CONTRADICTION', 'Square', 'Quadrilateral', 'Asserted'):
            assert part in err
        assert 'sides 3' in err and 'sides 4' in err

    def test_db(self: Self) -> None:
        """Preserve class definitions in storage."""
        with Database(':memory:') as db:
            db.load(GEOMETRY)
            with pytest.raises(ValueError, match='CONTRADICTION'):
                db.load(CONFLICT)
            assert len(db.history()) == 1
            query = 'SELECT ?x FROM Geometry WHERE ?x instance_of Polygon'
            assert db.query(query)['rows'] == [['Geometry.ABCD']]
            atom = db.why('Geometry', 'ABCD has_a sides 4')[-1]['atom']
            assert isinstance(atom, (list, tuple)) and atom[-1] == '4'

    def test_disjoint(self: Self) -> None:
        """Enforce disjoint class membership."""
        source = GEOMETRY + 'facts:\n  - ABCD instance_of Triangle\n'
        with pytest.raises(ValueError, match='disjoint'):
            validate_program(parse(source))

    def test_english(self: Self) -> None:
        """Translate class descriptions into English."""
        text = (CONCEPTS / 'classes.txt').read_text(encoding='utf-8')
        source = encode(text, 'Shapes')
        explanation = reasons(source)
        assert 'Shapes.ABCD is a Shapes.Quadrilateral because' in explanation
        assert cli_output('reason', '-', source=source) == explanation + '\n'
        assert 'Every Square is a Rectangle.' in decode(source)
        cli_output('roundtrip', '-', source=source)

    def test_loss_prevention(self: Self) -> None:
        """Reject translations that would lose conditions."""
        with pytest.raises(ValueError, match='outside concept English: axioms'):
            decode(GEOMETRY + 'axioms:\n  test: Square(ABCD)\n')
        with pytest.raises(ValueError, match='relation signature'):
            decode(COMPONENTS.replace('part_of', 'contains'))
        with pytest.raises(ValueError, match='cannot preserve'):
            decode(GEOMETRY.replace('Polygon', 'polygon'))
        with pytest.raises(ValueError, match='requires a typed ontology'):
            decode('ontology: Legacy')

    def test_membership(self: Self) -> None:
        """Check necessary and sufficient conditions and equivalence."""
        for case, source, subject, expected in [
            ('necessary', POLYGON, 'ABCD', 'Polygon'),
            ('sufficient', CLASSIFICATION, 'Frame', 'Shape Quadrilateral'),
            ('intersection', CLASSIFICATION, 'Tile', SQUARE_CLASSES),
            ('without-iff', NECESSARY_ONLY, 'Tile', TILE_CLASSES),
            ('equivalent', EQUIVALENT, 'Tile', SQUARE_CLASSES),
        ]:
            with self.subtests.test(case):
                name, facts, rules, _ = parse(source)
                proof, _ = close(facts, rules)
                entity = f'{name}.{subject}'
                classes = {c for p, x, c in proof if p == 'isa' and x == entity}
                assert classes == {f'{name}.{label}' for label in expected.split()}

    def test_missing_proof(self: Self) -> None:
        """Distinguish a missing goal from an unprovable one."""
        with pytest.raises(ValueError, match='expected a ground proof request'):
            reasons(encode('Every square is a rectangle.'))
        with pytest.raises(ValueError, match='no Horn derivation for Example.S'):
            reasons(encode('S is a square. Prove that S is a rectangle.'))

    def test_multiple_inheritance_conflict(self: Self) -> None:
        """Detect incompatible inherited conditions."""
        source = GEOMETRY.replace('    disjoint_with: Quadrilateral', '')
        source = source.replace('is: Rectangle', 'is: [Rectangle, Triangle]')
        with pytest.raises(ValueError, match='CONTRADICTION'):
            validate_program(parse(source))

    def test_part_domain(self: Self) -> None:
        """Require the same domain and range for transitive parts."""
        source = COMPONENTS.replace('  - Component', '  - Part\n  - Component')
        with pytest.raises(ValueError, match='part_of needs a common domain and range'):
            parse(source.replace('domain: Component', 'domain: Part', 1))

    def test_parts(self: Self) -> None:
        """Check relationships between parts and classes."""
        source = COMPONENTS.replace('prove:', '  - Battery depends_on Hub\nprove:')
        _, facts, rules, _ = parse(source)
        proof, _ = close(facts, rules)
        hub, bicycle = 'Components.Hub', 'Components.Bicycle'
        assert ('Components.part_of', hub, bicycle) in proof
        assert ('Components.part_of', bicycle, hub) not in proof
        assert ('Components.depends_on', 'Components.Controller', hub) not in proof

    def test_proofs(self: Self) -> None:
        """Check proofs from class descriptions."""
        for source, count in [(GEOMETRY, 3), (CLASSIFICATION, 4), (COMPONENTS, 1)]:
            out = cli_output('prove', '-', source=source)
            assert out.count('PROVED goal') == count

    def test_query_is_not_a_goal(self: Self) -> None:
        """Exclude queries from proof explanations."""
        query = 'queries:\n  q:\n    select: ?x\n    where: ?x is_a Polygon'
        assert reasons(GEOMETRY + query) == reasons(GEOMETRY)

    def test_roundtrip(self: Self) -> None:
        """Preserve meaning through a translation round trip."""
        for source in (GEOMETRY, CLASSIFICATION, COMPONENTS):
            program = parse(source)
            expected = dump_ir(program)
            assert dump_ir(parse(encode(decode(source), program[0]))) == expected
            assert dump_ir(parse(serialize(program))) == expected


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


@InvalidParseSuite.cases(
    [
        ('version: 1', compatibility_header(16), 'expected class name'),
        ('is: Polygon', 'is: Missing', 'expected class, found undeclared name'),
        ('is: Rectangle', 'is: [Rectangle, Rectangle]', 'list of distinct classes'),
        ('sides: 4', 'sides: false', 'expected Natural, found false'),
        ('has:', 'iff: true\n    has:', 'needs is or where conditions'),
        ('is: Rectangle', 'iss: Rectangle', 'unknown class field iss'),
        ('sides: Natural', 'sides: Text', 'expected a scalar type'),
        ('disjoint_with: Quadrilateral', 'disjoint_with: Triangle', 'with itself'),
        ('instances:', ATTRIBUTE.format('sides'), 'duplicate attribute'),
        ('instances:', ATTRIBUTE.format('right_angles'), 'single-valued attribute'),
    ],
)
class TestInvalidConcepts(InvalidParseSuite):
    """Reject invalid class descriptions."""

    example = GEOMETRY, CONCEPTS / 'geometry.model'


# !SECTION
