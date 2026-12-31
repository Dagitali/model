"""
:mod:`tests.integration.logic.test_i_spatial` module.

Check spatial declarations, closure, and incompatible facts.
"""

from typing import Self

import pytest

from modellang_core import Database
from tests import EXAMPLES
from tests.support.cli import invoke_json

# SECTION: CONSTANTS


SPATIAL = (EXAMPLES / 'temporal/spatial.model').read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


class TestSpatial:
    """Exercise spatial declarations through the CLI and database."""

    def test_spatial_closure(self: Self) -> None:
        """Compute spatial closure."""
        with Database(':memory:') as db:
            db.load(SPATIAL.replace('prove:', '  - Plaza adjacent_to Hall\nprove:'))
            query = 'SELECT ?x FROM Atlas WHERE '
            adjacent = db.query(query + 'Building adjacent_to ?x')
            inside = db.query(query + 'Room inside ?x')
        assert adjacent['rows'] == [['Atlas.Plaza']]
        assert inside['rows'] == [['Atlas.Building'], ['Atlas.Campus']]

    @pytest.mark.parametrize(
        ('declarations', 'column', 'message'),
        [
            ('Missing: [inside]', 3, 'Missing: expected class'),
            ('Place: [inside, near]', 19, "unknown spatial predicate 'near'"),
            ('Place: [above]', 3, 'below already denotes a class'),
            (
                'Place: [inside]\n  Site: [inside]',
                3,
                'duplicate spatial predicate inside',
            ),
            (
                'Place: [inside]\n  Site: [contains]',
                3,
                'duplicate spatial predicate contains',
            ),
        ],
    )
    def test_spatial_declaration_errors(
        self: Self,
        declarations: str,
        column: int,
        message: str,
    ) -> None:
        """
        Locate spatial errors on the domain that requested the relation.

        Parameters
        ----------
        declarations : str
            Spatial declarations ending in an invalid domain or relation.
        column : int
            One-based location of the declaration or unknown name.
        message : str
            Expected diagnostic detail.
        """
        source = f"""ontology: Atlas
version: 1
classes:
  - Place
  - Site
  - below
spatial:
  {declarations}
"""
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['line'] == len(source.splitlines())
        assert error['column'] == column
        assert message in error['message']

    def test_spatial_errors(self: Self) -> None:
        """Detect incompatible spatial facts."""
        for bad in (
            'Campus inside Room',
            'Room intersects Plaza',
            'Plaza intersects Room',
            'Plaza above Hall',
            'Room adjacent_to Room',
        ):
            with Database(':memory:') as db, pytest.raises(ValueError, match='spatial'):
                db.load(SPATIAL.replace('prove:', f'  - {bad}\nprove:'))

    @pytest.mark.parametrize(
        ('spatial', 'ordinary'),
        [('disjoint_from', 'intersects'), ('intersects', 'disjoint_from')],
    )
    def test_spatial_opt_in(
        self: Self,
        spatial: str,
        ordinary: str,
    ) -> None:
        """
        Apply spatial rules only to predicates declared as spatial.

        Parameters
        ----------
        spatial : str
            Symmetric relation opted into spatial reasoning.
        ordinary : str
            Directed relation whose name also occurs in the spatial vocabulary.
        """
        source = f"""ontology: Atlas
version: 1
classes:
  - Place
relations:
  {ordinary}:
    domain: Place
    range: Place
spatial:
  Place: [{spatial}]
instances:
  Place: [Room, Hall]
facts:
  - Room intersects Hall
  - Room disjoint_from Hall
"""
        with Database(':memory:') as db:
            db.load(source)
            query = 'SELECT ?x FROM Atlas WHERE Hall '
            assert db.query(f'{query}{spatial} ?x')['rows'] == [['Atlas.Room']]
            assert db.query(f'{query}{ordinary} ?x')['rows'] == []


# !SECTION
