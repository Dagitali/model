"""
:mod:`tests.unit.test_u_migration` module.

Test integrity checks before accepting a migrated database.
"""

from typing import Self
from unittest.mock import Mock

import pytest

from modellang_core.migration import integrity

# SECTION: TESTS


class TestMigrationIntegrity:
    """Exercise migration integrity."""

    def test_foreign_key_violation(self: Self) -> None:
        """Reject orphaned records even if the storage check passes."""
        db = Mock()
        check, foreign_keys = Mock(), Mock()
        check.fetchone.return_value = ('ok',)
        foreign_keys.fetchone.return_value = ('child', 1, 'parent', 0)
        db.conn.execute.side_effect = [check, foreign_keys]
        with pytest.raises(ValueError, match='database integrity check failed'):
            integrity(db)


# !SECTION
