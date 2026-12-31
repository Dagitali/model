"""
:mod:`tests.unit.storage.test_u_revision` module.

Test selection of stored revisions.
"""

from typing import Self

import pytest

from modellang_core.storage.revision import RevisionStore

# SECTION: TESTS


class TestRevisionSelection:
    """Check version boundaries before binding SQLite parameters."""

    @pytest.mark.parametrize(
        ('revision', 'message'),
        [
            (0, 'unknown ontology or revision: Demo 0'),
            (-1, 'nonnegative revision'),
            (True, 'expected a revision number'),
            ('-1', 'expected a revision number'),
            ('2026-12-21T03:17:27', 'time requires a UTC offset'),
            ('2026-12-21T03:17:27+01:90', 'invalid UTC offset'),
            ('2026-12-21T03:17:27-0060', 'invalid UTC offset'),
            ('2026-12-21T03:17:27+00:00:60', 'invalid UTC offset'),
            ('0001-01-01T00:00:00+01:00', 'outside the supported UTC calendar'),
            ('9999-12-31T23:59:59-01:00', 'outside the supported UTC calendar'),
            pytest.param(
                '9' * 5000,
                'revision exceeds SQLite integer range',
                id='long',
            ),
            (2**63 - 1, f'unknown ontology or revision: Demo {2**63 - 1}'),
            (2**63, 'revision exceeds SQLite integer range'),
            (str(2**63), 'revision exceeds SQLite integer range'),
        ],
    )
    def test_invalid_revision(
        self: Self,
        revision: int | str,
        message: str,
    ) -> None:
        """
        Preserve the requested version in lookup and range diagnostics.

        Parameters
        ----------
        revision : int or str
            Missing revision, invalid selector, or out-of-range timestamp.
        message : str
            Expected validation diagnostic.
        """
        with RevisionStore(':memory:') as db, pytest.raises(ValueError, match=message):
            db.revision('Demo', revision)


# !SECTION
