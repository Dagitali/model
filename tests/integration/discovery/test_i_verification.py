"""
:mod:`tests.integration.discovery.test_i_verification` module.

Check consistency, proofs, and counterexamples for proposed goals.
"""

from typing import Any, ClassVar, Self

import pytest

from modellang_core import close, discover, parse
from tests.support import checked_field
from tests.support.discovery import (
    GEOMETRY,
    OPEN_WORLD,
    QUESTION,
    SAMPLE,
    find,
)

# SECTION: TESTS


class TestDiscovery:
    """Exercise conjecture generation and refutation."""

    rows: ClassVar[list[dict[str, Any]]]

    # SECTION: FIXTURES

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """Load the shared discovery fixture."""
        cls.rows = discover(GEOMETRY, prove=True)

    # !SECTION

    # SECTION: TESTS

    def test_inconsistent(self: Self) -> None:
        """Detect an inconsistent discovery theory."""
        with pytest.raises(ValueError, match='inconsistent'):
            discover(OPEN_WORLD + 'axioms:\n  impossible: ¬A(Item)\n', prove=True)

    def test_intersection(self: Self) -> None:
        """Find overlapping class memberships."""
        classes = ('Square', 'Rectangle', 'Rhombus')
        r = find(self.rows, *classes, kind='equivalence')
        assert r['status'] == 'PROVED'
        assert 'intersection' in r['dependencies']
        declarations, axioms = GEOMETRY.split('axioms:', 1)
        rows = discover(
            declarations + 'rules:' + axioms.split('rules:', 1)[1],
            prove=True,
        )
        assert find(rows, *classes, kind='equivalence')['status'] == 'UNKNOWN'

    def test_no_assumption(self: Self) -> None:
        """Keep proposed conclusions out of the premises."""
        src = SAMPLE + 'conjectures:\n  wish:\n    statement: B(Item)\n'
        assert discover(src, prove=True)[0]['status'] == 'UNKNOWN'
        _, facts, rules, _ = parse(src)
        assert ('isa', 'Sample.Item', 'Sample.B') not in close(facts, rules)[0]

    def test_question(self: Self) -> None:
        """Ask about a particular candidate."""
        rows = discover(GEOMETRY, question=QUESTION)
        for row in rows:
            assert 'Quadrilateral' not in checked_field(row, 'classes', list)
        assert find(rows, 'Rectangle', 'Square')['status'] == 'REFUTED'
        for question, reason in [
            (
                QUESTION.replace('squares', 'circles'),
                'unknown or ambiguous class circles',
            ),
            ('Find all the shapes', 'expected What relationships'),
            (
                'What relationships can you discover among squares and squares?',
                'name at least two classes',
            ),
        ]:
            with pytest.raises(ValueError, match=reason):
                discover(GEOMETRY, question=question)

    def test_redundancy_and_inheritance(self: Self) -> None:
        """Separate redundant proposals from inheritance."""
        assert find(self.rows, 'Square', 'Rectangle')['status'] == 'REDUNDANT'
        assert find(self.rows, 'Square', 'Quadrilateral')['status'] == 'PROVED'
        source = GEOMETRY.partition('conjectures:')[0]
        rows = discover(source.replace('    - implication\n', ''))
        inherited = find(rows, 'Square', 'Quadrilateral', kind='inheritance')
        assert inherited['status'] == 'SUPPORTED'

    def test_refutation(self: Self) -> None:
        """Refute a candidate conjecture."""
        r = find(self.rows, 'Rectangle', 'Square')
        assert (r['status'], r['name'], r['confidence']) == (
            'REFUTED',
            'rectangle_is_square',
            '1/2',
        )
        assert r['counterexample']['individual'] == 'Geometry.Panel'
        assert ['Geometry.width', 'Geometry.Panel', '4'] in r['counterexample']['facts']
        assert 'equal_sides' in r['dependencies']
        assert len({r['statement'] for r in self.rows}) == len(self.rows)

    # !SECTION


# !SECTION
