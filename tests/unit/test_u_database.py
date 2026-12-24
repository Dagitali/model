"""
:mod:`tests.unit.test_u_database` module.

Test rollback and connection reuse after a failed write.
"""

from typing import Self

import pytest

from modellang_core.database import Database

# SECTION: TESTS


class TestDatabaseTransactions:
    """Exercise database transactions."""

    def test_rollback(self: Self) -> None:
        """Discard a failed transaction without closing the database."""
        with Database(':memory:') as db:
            with pytest.raises(ValueError, match='nested transactions'):
                with db.transaction():
                    db.load('ontology: Example\nversion: 1\n')
                    with db.transaction():
                        pytest.fail('Nested transaction unexpectedly opened')
            assert not db.history()


# !SECTION
