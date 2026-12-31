"""
:mod:`tests.integration.discovery.test_i_conjectures` module.

Check discovery plans, named candidates, and generation limits.
"""

from typing import Self

import pytest

from modellang_core import discover, parse
from tests.support import InvalidInputSuite
from tests.support.discovery import GEOMETRY, OPEN_WORLD, SEQUENCES, find
from tests.support.headers import compatibility_header

# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        (
            SEQUENCES.replace('version: 1', compatibility_header(21)),
            'line 4: unknown section sequences',
        ),
        (SEQUENCES.replace('1, 3', 'x, 3'), 'line 5: expected named integer sequence'),
        (
            SEQUENCES.replace('differences', 'random'),
            'line 10: expected distinct choices',
        ),
        (
            SEQUENCES.replace('triangular:', 'missing:', 1),
            'line 9: unknown sequence triangular',
        ),
        (GEOMETRY.replace('automatic', 'assume'), 'automatic strategy'),
        (
            GEOMETRY
            + '  duplicate:\n    statement: ∀ ?x. Rectangle(?x) ⇒ Square(?x)\n',
            'duplicate conjecture',
        ),
        (
            OPEN_WORLD.replace('  - B', ''.join(f'  - C{i}\n' for i in range(23))),
            'discovery exceeds 500 goals',
        ),
        (
            GEOMETRY.replace('scope: Quadrilateral', 'scope: Unknown'),
            'unknown local discovery scope',
        ),
        (
            GEOMETRY.replace('Square(?x)\n    strategy', 'Bogus(?x)\n    strategy'),
            'Bogus: expected class',
        ),
    ],
    ids='header terms strategy sequence method duplicate limit scope class'.split(),
)
class TestInvalidDiscovery(InvalidInputSuite):
    """Reject malformed discovery inputs."""


class TestConjectures:
    """Exercise bounded candidate generation."""

    def test_default_relationships(self: Self) -> None:
        """Use default relationships when only the scope is specified."""
        rows = discover(GEOMETRY.partition('  relationships:')[0])
        assert {r['kind'] for r in rows} == {'implication', 'equivalence'}

    def test_named_goal(self: Self) -> None:
        """Attach observations to a conjecture with a renamed variable."""
        statement = '∀ ?x. Rectangle(?x) ⇒ Square(?x)'
        source = GEOMETRY.replace(statement, statement.replace('?x', '?shape'))
        rows = discover(source)
        assert len(rows) == len(discover(GEOMETRY))
        goal = find(rows, 'Rectangle', 'Square')
        assert goal['name'] == 'rectangle_is_square'
        assert (goal['support'], goal['trials']) == (1, 2)

    def test_named_goal_at_limit(self: Self) -> None:
        """Merge the last implication before enforcing the goal cap."""
        # 22 × 21 implications and 38 separate claims fill the plan exactly.
        classes = ''.join(f'  - C{i:02}\n' for i in range(22))
        instances = ''.join(f'  Item{i}: C00\n' for i in range(38))
        claims = ''.join(
            f'  goal{i}:\n    statement: C00(Item{i})\n' for i in range(38)
        )
        source = (
            f'ontology: Sample\nversion: 1\nclasses:\n{classes}instances:\n{instances}'
            'discover:\n  relationships:\n    - implication\n'
            f'conjectures:\n{claims}  last:\n    statement: ∀ ?item. C21(?item) ⇒ C20(?item)\n'
        )
        rows = discover(source)
        assert len(rows) == 500
        assert find(rows, 'C21', 'C20')['name'] == 'last'
        with pytest.raises(ValueError, match='discovery exceeds 500 goals'):
            parse(source + '  extra:\n    statement: C01(Item0)\n')

    def test_named_goal_duplicate(self: Self) -> None:
        """Locate a repeated claim at its second statement."""
        source = (
            GEOMETRY + '  again:\n    statement: ∀ ?r. Rectangle(?r) ⇒ Square(?r)\n'
        )
        line = len(source.splitlines())
        with pytest.raises(ValueError, match=f'line {line}: duplicate conjecture'):
            parse(source)


# !SECTION
