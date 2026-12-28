"""
:mod:`tests.integration.test_i_database` module.

Test persistent snapshots and incremental inference.

Notes
-----
Compare results across revisions, rollbacks, and query plans.
"""

import json
import sqlite3
from typing import Self

import pytest

from modellang_core import Database
from tests import EXAMPLES
from tests.support import checked_field, routes
from tests.support.cli import cli_error, cli_output, invoke, invoke_json
from tests.support.routes import EXTENDED, ROUTE_QUERY, ROUTES
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestDatabase(routes.RouteStoreSuite, SubtestSuite):
    """Exercise persistent snapshots and incremental inference."""

    def test_alias_and_sources(self: Self) -> None:
        """Preserve import aliases and source text."""
        file = EXAMPLES / 'modules/gallery.model'
        self.db.load(file.read_text(encoding='utf-8'), file)
        assert self.db.query('SELECT ?x FROM Gallery WHERE ?x is_a geo.Rhombus')[
            'rows'
        ] == [['Gallery.S']]
        exported = self.db.export('Gallery', fmt='json')
        assert isinstance(exported, dict)
        modules = checked_field(exported, 'modules', dict)
        assert 'Geo' in modules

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

    def test_backup(self: Self) -> None:
        """Read back a snapshot backup."""
        dest = self.file.with_suffix('.copy')
        self.db.backup(dest)
        with Database(dest) as clone:
            assert clone.export('Routes', fmt='json') == self.db.export(
                'Routes',
                fmt='json',
            )
        with pytest.raises(FileExistsError):
            self.db.backup(dest)
        with pytest.raises(FileExistsError):
            Database(self.file, create=True)
        invalid = dest.with_suffix('.invalid')
        sqlite3.connect(invalid).close()
        with pytest.raises(ValueError):
            Database(invalid)

    def test_benchmark(self: Self) -> None:
        """Cross-check the database benchmark."""
        stats = invoke_json(dict, 'db', 'benchmark', '--nodes', '10', '--repeat', '2')
        assert stats['derived'] == 45
        assert stats['incremental_processed'] < stats['rebuild_processed']

    def test_cache_after_rollback(self: Self) -> None:
        """Invalidate cached results on rollback."""
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED)
        self.db.load(ROUTES)
        assert len(checked_field(self.db.query(ROUTE_QUERY), 'rows', list)) == 2
        assert self.db.storage('Routes')['logical_edges'] == 9

    def test_checkpoint(self: Self) -> None:
        """Check persistence across checkpoints."""
        for n in range(2, 37):
            self.db.load(routes.chain(n))
            stats = self.db.storage('Chain')
            assert checked_field(stats, 'segments', int) <= 32
            revision = checked_field(self.db.revision('Chain'), 'id', int)
            assert stats['logical_edges'] == len(self.db.proof(revision))
        self.db.migrate(self.out)
        query = 'SELECT ?v FROM Chain WHERE N0 path ?v'
        with Database(self.out) as migrated:
            for n in (2, 33, 34, 36):
                result = self.db.query(query, at=n - 1)
                assert len(checked_field(result, 'rows', list)) == n - 1
                assert migrated.query(query, at=n - 1) == result

    def test_cli(self: Self) -> None:
        """Run database commands."""
        path = self.file
        args = ('db', 'import', path, routes.EXTENDED_PATH)
        assert not invoke_json(dict, *args, '--dry-run')['committed']
        cli_error(*args, path.with_suffix('.missing'))
        revisions = self.db.history()
        assert invoke_json(list, 'db', 'history', path) == revisions
        assert len(revisions) == 1
        storage = invoke_json(dict, 'db', 'storage', path, 'Routes')
        assert storage == self.db.storage('Routes')
        assert cli_output('db', 'export', path, 'Routes') == ROUTES
        cli_output(*args)
        cli_output('db', 'query', path, ROUTE_QUERY)
        cli_output('db', 'why', path, 'Routes', 'A reachable D')
        cli_output('db', 'plan', path, ROUTE_QUERY)
        cli_output('db', 'revert', path, 'Routes', '--at', '1')

    def test_cli_snapshots(self: Self) -> None:
        """Keep query results through CLI backup, restore, and migration."""
        source = self.file.with_suffix('.new.modeldb')
        assert invoke_json(dict, 'db', 'init', source) == {'created': str(source)}
        cli_output('db', 'import', source, routes.ROUTES_PATH)
        expected = self.db.query(ROUTE_QUERY)['rows']
        for operation in ('backup', 'restore', 'migrate'):
            destination = self.file.with_suffix(f'.{operation}.modeldb')
            cli_output('db', operation, source, destination)
            with Database(destination) as snapshot:
                assert snapshot.query(ROUTE_QUERY)['rows'] == expected
            source = destination

    def test_cycle(self: Self) -> None:
        """Handle cyclic derivations."""
        self.db.load(ROUTES.replace('rules:', '  - C direct A\nrules:'))
        assert self.db.query(ROUTE_QUERY)['rows'] == [
            ['Routes.A'],
            ['Routes.B'],
            ['Routes.C'],
        ]
        assert self.db.query('SELECT COUNT(*) FROM Routes WHERE ?x direct+ ?x')[
            'rows'
        ] == [[3]]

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

    def test_history(self: Self) -> None:
        """Inspect earlier revisions."""
        self.db.load(EXTENDED)
        rows = self.db.query(ROUTE_QUERY.replace(' WHERE', ' AS OF 1 WHERE'))
        created = self.first['created']
        assert isinstance(created, (int, str))
        assert rows == self.db.query(ROUTE_QUERY, at=created)
        restored = self.db.revert('Routes', 1)
        assert restored['version'] == 3
        assert self.db.query(ROUTE_QUERY)['rows'] == rows['rows']
        previous_rows = self.db.query(ROUTE_QUERY, at=2)['rows']
        assert isinstance(previous_rows, list)
        assert len(previous_rows) == 3
        assert len(self.db.history('Routes')) == 3
        with pytest.raises(ValueError, match='unknown ontology or revision: Routes 99'):
            self.db.revert('Routes', 99)

    def test_increment(self: Self) -> None:
        """Extend an existing closure incrementally."""
        r = self.db.load(EXTENDED)
        assert (r['mode'], r['processed']) == ('incremental', 4)
        assert self.db.query(ROUTE_QUERY) == self.db.query(
            ROUTE_QUERY.replace('direct+', 'reachable'),
        )
        assert self.db.load(EXTENDED)['processed'] == 0
        assert self.db.load(ROUTES)['mode'] == 'rebuild'
        rows = self.db.query(ROUTE_QUERY)['rows']
        assert isinstance(rows, list)
        assert ['Routes.D'] not in rows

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

    def test_invalidated_proof(self: Self) -> None:
        """Recheck proofs invalidated by edits."""
        with Database(self.file) as other:
            other.conn.execute("UPDATE edges SET reason='bogus' WHERE asserted=0")
        with pytest.raises(ValueError):
            self.db.load(EXTENDED)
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

    def test_other_writer(self: Self) -> None:
        """Observe updates from another connection."""
        with Database(self.file) as other:
            other.load(EXTENDED)
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['shared_edges'] == 13
        assert len(checked_field(self.db.query(ROUTE_QUERY), 'rows', list)) == 3

    def test_pattern_limit(self: Self) -> None:
        """Count the final pattern toward the join limit."""
        pattern = 'A direct ?end'
        query = 'SELECT ?end FROM Routes WHERE ' + ' AND '.join([pattern] * 32)
        assert self.db.query(query)['rows'] == [['Routes.B']]
        with pytest.raises(ValueError, match='at most 32 joined patterns'):
            self.db.query(query + ' AND ' + pattern, plan=True)

    def test_persistent(self: Self) -> None:
        """Reopen stored ontology snapshots."""
        with Database(self.file) as other:
            assert other.query(ROUTE_QUERY)['rows'] == [['Routes.B'], ['Routes.C']]
            with self.db.transaction():
                self.db.load(EXTENDED)
                assert other.query(ROUTE_QUERY)['version'] == 1
                assert self.db.query(ROUTE_QUERY)['version'] == 2
            assert other.query(ROUTE_QUERY)['version'] == 2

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

    def test_promote(self: Self) -> None:
        """Check promotion of a stored snapshot."""
        self.db.load(ROUTES.replace('rules:', '  - A reachable C\nrules:'))
        assert self.db.why('Routes', 'A reachable C')[-1]['asserted']
        assert not self.db.why('Routes', 'A reachable C', 1)[-1]['asserted']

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

    def test_rollback(self: Self) -> None:
        """Restore state after a failed transaction."""
        with (
            pytest.raises(ValueError, match='line 1: expected key'),
            self.db.transaction(),
        ):
            self.db.load(EXTENDED)
            self.db.load('invalid')
        with self.db.transaction(dry_run=True):
            self.db.load(EXTENDED)
        assert len(self.db.history()) == 1

    def test_rollback_invalid_offset(self: Self) -> None:
        """Reject a malformed historical selector before appending a revert."""
        before = self.db.history()
        message = cli_error(
            'db',
            'revert',
            self.file,
            'Routes',
            '--at',
            '9998-01-01T12:00:00+01:90',
        )
        assert 'invalid UTC offset' in message
        assert self.db.history() == before

    def test_rule_change(self: Self) -> None:
        """Recompute consequences after changing a rule."""
        src = ROUTES.replace('  onward:', '  # onward:')
        assert self.db.load(src)['mode'] == 'rebuild'
        assert self.db.query(ROUTE_QUERY.replace('direct+', 'reachable'))['rows'] == [
            ['Routes.B'],
        ]

    def test_shared_premise(self: Self) -> None:
        """List a shared premise once, before both steps that depend on it."""
        rule = 'shared: ?x direct ?y ∧ ?x reachable ?y ⇒ ?y reachable ?x'
        self.db.load(ROUTES.replace('rules:', f'rules:\n  {rule}'))
        premise, intermediate, conclusion = self.db.why('Routes', 'B reachable A')
        assert premise['atom'] == ('Routes.direct', 'Routes.A', 'Routes.B')
        assert intermediate['parents'] == [premise['atom']]
        assert conclusion['parents'] == [premise['atom'], intermediate['atom']]

    def test_shared_storage(self: Self) -> None:
        """Share unchanged data across revisions."""
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['written_edges'] == 4
        assert self.db.storage('Routes')['shared_edges'] == 9
        self.db.load(EXTENDED)
        assert self.db.storage('Routes')['written_edges'] == 0
        self.db.revert('Routes', 1)
        assert self.db.storage('Routes')['written_edges'] == 0
        self.db.load(EXTENDED)
        assert self.db.why('Routes', 'A reachable D') == self.db.why(
            'Routes',
            'A reachable D',
            2,
        )
        exported = self.db.export('Routes', fmt='json')
        assert isinstance(exported, dict)
        assert isinstance(exported['edges'], list)
        assert len(exported['edges']) == 13

    @pytest.mark.parametrize('action', ['query', 'plan'])
    def test_timestamp_selection(
        self: Self,
        action: str,
    ) -> None:
        """
        Match the documented history boundary across equivalent offsets.

        Parameters
        ----------
        action : str
            Database command to run against a copy of the published example.
        """
        self.out.write_bytes((EXAMPLES / 'database/shared.modeldb').read_bytes())
        args = ('db', action, self.out, ROUTE_QUERY, '--at')
        first = invoke_json(dict, *args, '1')
        assert invoke_json(dict, *args, '2026-12-21T03:17:27.440636Z') == first
        assert invoke_json(dict, *args, '2026-12-20T22:17:27.440636-05:00') == first
        assert invoke_json(dict, *args, '2026-12-21T03:17:27.444380Z') == first
        assert invoke_json(dict, *args, '2026-12-21T03:17:27.444381Z')['version'] == 2
        assert 'unknown ontology or revision' in cli_error(
            *args,
            '2026-12-21T03:17:27.440635Z',
        )

    def test_uncertainty(self: Self) -> None:
        """Retain uncertainty in stored results."""
        self.db.load(
            (EXAMPLES / 'semantics/campus.model').read_text(encoding='utf-8'),
        )
        assert self.db.query('SELECT ?x FROM Example WHERE ?x is_a Teacher')[
            'rows'
        ] == [['Example.Ada']]
        exported = self.db.export('Example', fmt='ir')
        assert isinstance(exported, str)
        assert json.loads(exported)['uncertain']

    @pytest.mark.parametrize('report', ['search', 'analogy', 'citations', 'induction'])
    def test_missing_report(
        self: Self,
        report: str,
    ) -> None:
        """
        Diagnose reports unavailable in the route snapshot.

        Parameters
        ----------
        report : str
            Database command for the requested report.
        """
        code, output, error = invoke('db', report, self.file, 'Routes')
        assert (code, output) == (2, '')
        assert error.startswith(f'model db {report}: no ')
        assert 'Routes' in error


# !SECTION
