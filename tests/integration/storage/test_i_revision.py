"""
:mod:`tests.integration.storage.test_i_revision` module.

Check database revision behavior.
"""

from typing import Self

import pytest

from tests import EXAMPLES
from tests.support import routes
from tests.support.cli import cli_error, invoke, invoke_json
from tests.support.routes import EXTENDED, ROUTE_QUERY
from tests.support.subtests import SubtestSuite

# SECTION: TESTS


class TestRevision(routes.RouteStoreSuite, SubtestSuite):
    """Exercise the database revision interface."""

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
