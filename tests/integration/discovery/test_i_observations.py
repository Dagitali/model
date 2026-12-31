"""
:mod:`tests.integration.discovery.test_i_observations` module.

Compare empirical support and exact confidence with logical verdicts.
"""

from typing import Self

from modellang_core import discover
from tests.support.discovery import GEOMETRY, OPEN_WORLD, RELATIONS, find

# SECTION: TESTS


class TestObservations:
    """Measure support without changing the underlying premises."""

    def test_confidence_is_not_proof(self: Self) -> None:
        """Keep confidence scores distinct from proof verdicts."""
        r = find(discover(GEOMETRY, prove=True), 'Parallelogram', 'Rectangle')
        assert (r['confidence'], r['status']) == ('1', 'UNKNOWN')
        rows = discover(GEOMETRY)
        assert find(rows, 'Parallelogram', 'Rectangle')['status'] == 'SUPPORTED'

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty for incomplete observations."""
        rows = discover(OPEN_WORLD)
        assert find(rows, 'A', 'B')['status'] == 'PROPOSED'
        assert find(rows, 'B', 'A')['confidence'] is None
        assert {r['status'] for r in discover(OPEN_WORLD, prove=True)} == {'UNKNOWN'}

    def test_relation(self: Self) -> None:
        """Generate relationship candidates."""
        rows = discover(RELATIONS, prove=True)
        assert {r['kind'] for r in rows} == {'symmetry', 'transitivity'}
        assert all(r['status'] == 'PROVED' and r['confidence'] == '1' for r in rows)
        support = {r['kind']: r['support'] for r in rows}
        assert support['transitivity'] == 27

    def test_sparse_transitivity(self: Self) -> None:
        """Count two-edge paths even when their conclusion is absent."""
        facts, _, options = RELATIONS.partition('rules:')
        source = (
            facts
            + '  - C connected A\n  - A connected C\ndiscover:'
            + options.split('discover:')[1]
        )
        rows = discover(source)
        row = next(r for r in rows if r['kind'] == 'transitivity')
        assert (row['trials'], row['support'], row['confidence']) == (5, 1, '1/5')
        assert row['observations'] == [
            ('Connections.A', 'Connections.B', 'Connections.C'),
        ]
        assert row['status'] == 'PROPOSED'


# !SECTION
