"""
:mod:`tests.unit.storage.test_u_migration` module.

Test integrity checks before accepting a migrated database.
"""

from typing import Self

import pytest

from modellang_core.storage.database import Database
from modellang_core.storage.migration import integrity

# SECTION: TESTS


class TestMigrationIntegrity:
    """Exercise migration integrity."""

    def test_foreign_key_violation(
        self: Self,
        orphaned_database: Database,
    ) -> None:
        """
        Reject orphaned records even if the storage check passes.

        Parameters
        ----------
        orphaned_database : Database
            Store with a missing parent row.
        """
        with pytest.raises(
            ValueError,
            match='database integrity check failed',
        ):
            integrity(orphaned_database)  # type: ignore[no-untyped-call]


# !SECTION
