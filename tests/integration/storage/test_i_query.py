"""
:mod:`tests.integration.storage.test_i_query` module.

Check database query behavior.
"""

from typing import Self

import pytest

from tests import EXAMPLES
from tests.support import checked_field, routes
from tests.support.routes import ROUTE_QUERY, ROUTES
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestQuery(routes.RouteStoreSuite, SubtestSuite):
    """Exercise the database query interface."""

    def test_at_relation(self: Self) -> None:
        """Distinguish a relation named at from a trailing date filter."""
        self.db.load(ROUTES.replace('direct', 'at'))
        query = 'SELECT ?end FROM Routes WHERE A at ?via AND ?via at ?end'
        assert self.db.query(query)['rows'] == [['Routes.C']]
        assert self.db.query(query, plan=True)['patterns'] == [
            ('Routes.at', 'Routes.A', '?via', False),
            ('Routes.at', '?via', '?end', False),
        ]
        assert self.db.why('Routes', 'A at B')[0]['asserted']
        assert self.db.query(query + ' AT 2024-01-01')['rows'] == [['Routes.C']]
        with pytest.raises(ValueError, match='expected YYYY-MM-DD'):
            self.db.query(query + ' AT yesterday')

    def test_explanation(self: Self) -> None:
        """Trace the support for a stored conclusion."""
        self.db.load(
            (EXAMPLES / 'interop/geometry.model').read_text(encoding='utf-8'),
        )
        proof = self.db.why('Geometry', 'S has_a sides 4')
        assert checked_field(proof[-1], 'atom', tuple)[-1] == '4'
        evidence = proof[0]['evidence']
        assert isinstance(evidence, dict)
        assert 'Geometry.drawing' in evidence
        with pytest.raises(ValueError):
            self.db.why('Geometry', 'S has_a sides 6')

    def test_invalid(self: Self) -> None:
        """Reject invalid database operations."""
        for text, reason in [
            ('DELETE FROM edges', 'expected SELECT'),
            (ROUTE_QUERY + '; DROP TABLE edges', 'expected <subject>'),
            (ROUTE_QUERY.replace('?end FROM', '?z FROM'), 'distinct bound variables'),
            (ROUTE_QUERY + ' LIMIT 0', 'LIMIT must be'),
            (ROUTE_QUERY.replace('direct+', 'unknown+'), 'requires a relation'),
            (ROUTE_QUERY + ' ORDER BY ?missing', 'needs a projected variable'),
            (ROUTE_QUERY.replace('Routes', 'Bogus'), 'unknown ontology or revision'),
            ('DISCOVER BAD FROM Routes', 'invalid DISCOVER query'),
            ('DISCOVER ALL FROM Routes', 'no discoveries stored'),
        ]:
            with self.subtests.test(text=text), pytest.raises(ValueError, match=reason):
                self.db.query(text)
        assert len(self.db.history()) == 1

    def test_keyword_predicates(self: Self) -> None:
        """Parse joins and row limits only after complete patterns."""
        self.db.load("""ontology: Map
version: 1
classes:
  - Place
attributes:
  limit:
    domain: Place
    range: Natural
relations:
  and:
    domain: Place
    range: Place
instances:
  Place: [A, B]
properties:
  A:
    limit: 2
    and: B
  B:
    limit: 2
""")
        query = 'SELECT ?x FROM Map WHERE ?x has_a limit 2'
        assert self.db.query(query)['rows'] == [['Map.A'], ['Map.B']]
        assert self.db.query(query + ' ORDER BY ?x DESC LIMIT 1')['rows'] == [['Map.B']]
        joined = 'SELECT ?x FROM Map WHERE ?x and ?y AND ?y limit 2'
        assert self.db.query(joined)['rows'] == [['Map.A']]
        assert self.db.query(joined.replace(' AND ', '∧'))['rows'] == [['Map.A']]
        plan = self.db.query(joined, plan=True)
        assert len(checked_field(plan, 'patterns', list)) == 2
        assert 'cap' not in checked_field(plan, 'parameters', dict)

    @pytest.mark.parametrize('plan', [False, True], ids=['query', 'plan'])
    def test_long_decimal_clauses(
        self: Self,
        plan: bool,
    ) -> None:
        """
        Apply numeric bounds independently of Python's integer digit cap.

        Parameters
        ----------
        plan : bool
            Inspect a plan or execute the graph query.
        """
        padded = '0' * 5000 + '1'
        query = ROUTE_QUERY.replace(' WHERE', f' AS OF {padded} WHERE')
        assert self.db.query(f'{query} LIMIT {padded}', plan=plan) == self.db.query(
            ROUTE_QUERY + ' LIMIT 1',
            at=1,
            plan=plan,
        )
        with pytest.raises(ValueError, match='LIMIT must be 1..1000000'):
            self.db.query(ROUTE_QUERY + ' LIMIT ' + '9' * 5000, plan=plan)

    def test_pattern_limit(self: Self) -> None:
        """Count the final pattern toward the join limit."""
        pattern = 'A direct ?end'
        query = 'SELECT ?end FROM Routes WHERE ' + ' AND '.join([pattern] * 32)
        assert self.db.query(query)['rows'] == [['Routes.B']]
        with pytest.raises(ValueError, match='at most 32 joined patterns'):
            self.db.query(query + ' AND ' + pattern, plan=True)

    def test_planner(self: Self) -> None:
        """Inspect query plan selection."""
        report = self.db.query(
            'SELECT ?x FROM Routes WHERE ?x is_a Stop AND ?x direct C',
            plan=True,
        )
        assert isinstance(report, dict)
        patterns = checked_field(report, 'patterns', list)
        assert isinstance(patterns[0], tuple)
        assert patterns[0][0] == 'Routes.direct'
        plan = checked_field(report, 'plan', list)
        assert any('SEARCH' in row for row in plan)
        sql = checked_field(report, 'sql', str)
        assert 'Routes.C' not in sql
        parameters = checked_field(report, 'parameters', dict)
        assert 'Routes.C' in parameters.values()

    def test_queries(self: Self) -> None:
        """Check projected database results."""
        query = 'select ?a, ?c from Routes where ?a direct ?b and ?b direct ?c'
        assert self.db.query(query)['rows'] == [['Routes.A', 'Routes.C']]
        assert self.db.query(ROUTE_QUERY + ' ORDER BY ?end DESC LIMIT 1;')['rows'] == [
            ['Routes.C'],
        ]
        assert self.db.query('SELECT * FROM Routes WHERE A is_a ?type')['rows'] == [
            ['Routes.Stop'],
        ]
        assert self.db.query('SELECT COUNT(*) FROM Routes WHERE ?a direct+ ?b')[
            'rows'
        ] == [[3]]

    def test_shared_premise(self: Self) -> None:
        """List a shared premise once, before both steps that depend on it."""
        rule = 'shared: ?x direct ?y ∧ ?x reachable ?y ⇒ ?y reachable ?x'
        self.db.load(ROUTES.replace('rules:', f'rules:\n  {rule}'))
        premise, intermediate, conclusion = self.db.why('Routes', 'B reachable A')
        assert premise['atom'] == ('Routes.direct', 'Routes.A', 'Routes.B')
        assert intermediate['parents'] == [premise['atom']]
        assert conclusion['parents'] == [premise['atom'], intermediate['atom']]


# !SECTION
