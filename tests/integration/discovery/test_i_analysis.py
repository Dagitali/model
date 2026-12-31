"""
:mod:`tests.integration.discovery.test_i_analysis` module.

Compare direct analysis with stored discoveries across revisions.
"""

import json
from typing import Self

import pytest

from modellang_core import Database, discover, parse
from tests.support import InvalidInputSuite, checked_field
from tests.support.discovery import (
    DISCOVERY_DIR,
    GEOMETRY,
    SAMPLE,
)
from tests.support.workspace import FileSuite

# SECTION: TESTS


@InvalidInputSuite.cases(
    [
        ('ontology: Sample', 'discovery requires a typed ontology'),
        (SAMPLE, 'expected discover, sequences or conjectures'),
    ],
)
class TestMissingDiscoveryPlan(InvalidInputSuite):
    """Require a typed source with a discovery plan."""

    parse_input = staticmethod(discover)


class TestDiscoveryStorage(FileSuite):
    """Compare discovery queries across database revisions."""

    filename = 'example.modeldb'

    def test_persistence(self: Self) -> None:
        """Store and retrieve discovery results."""
        panel = '  Panel:\n    width: 4\n    height: 3\n'
        initial = GEOMETRY.replace('  Panel: Rectangle\n', '').replace(panel, '')
        with Database(self.path, create=True) as db:
            db.load(initial)
            db.load(GEOMETRY)
        with Database(self.path) as db:
            q = 'DISCOVER CONJECTURES FROM Geometry'
            original = checked_field(db.query(q + ' AS OF 1'), 'rows', list)
            assert original[0]['status'] == 'UNKNOWN'
            assert checked_field(db.query(q), 'rows', list)[0]['status'] == 'REFUTED'
            db.revert('Geometry', 1)
            assert db.query(q)['rows'] == original == db.query(q, at=1)['rows']

    def test_query(self: Self) -> None:
        """Query stored conjectures."""
        with Database(':memory:') as db:
            db.load(GEOMETRY)
            q = 'DISCOVER IMPLICATIONS FROM Geometry WHERE confidence >= 0.95 ORDER BY support DESC'
            rows = checked_field(db.query(q), 'rows', list)
            assert {r['confidence'] for r in rows} == {'1'}
            assert db.query(q + ' LIMIT 2')['rows'] == rows[:2]
            assert 'plan' in db.query(q, plan=True)
            assert db.query('DISCOVER INHERITANCE FROM Geometry')['rows']
            with pytest.raises(ValueError, match='confidence must be'):
                db.query(q.replace('0.95', '1.01'))
            with pytest.raises(ValueError, match='choose --at or AS OF'):
                db.query('DISCOVER ALL FROM Geometry AS OF 1', at=1)

    @pytest.mark.parametrize('stem', ['geometry', 'initial', 'relations', 'sequences'])
    def test_stored_candidates(
        self: Self,
        stem: str,
    ) -> None:
        """
        Match ordered candidates, exact confidence, and verification evidence.

        Parameters
        ----------
        stem : str
            Discovery example without its extension.
        """
        source = (DISCOVERY_DIR / f'{stem}.model').read_text(encoding='utf8')
        scope, _, _, _ = parse(source)
        expected = json.loads(json.dumps(discover(source, prove=True)))
        with Database(':memory:') as db:
            db.load(source)
            query = f'DISCOVER ALL FROM {scope}'
            assert db.query(query)['rows'] == expected
            assert db.query(query + ' LIMIT 2')['rows'] == expected[:2]


# !SECTION
