"""
:mod:`tests.support.routes` module.

Share isolated route stores between snapshot and migration tests.
"""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import ClassVar, Self

import pytest

from modellang_core import Database
from modellang_core.storage import benchmark
from tests import EXAMPLES

# SECTION: CONSTANTS


ROUTES_PATH = EXAMPLES / 'database/routes.model'
EXTENDED_PATH = ROUTES_PATH.with_name('extended.model')
ROUTE_QUERY = 'SELECT ?end FROM Routes WHERE A direct+ ?end'
ROUTES = ROUTES_PATH.read_text(encoding='utf8')
EXTENDED = EXTENDED_PATH.read_text(encoding='utf8')
chain: Callable[[int], str] = benchmark.chain


# !SECTION


# SECTION: CLASSES


class RouteStoreSuite:
    """Isolate a new route database or a copy of an existing snapshot."""

    snapshot: ClassVar[Path | None] = None

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> Iterator[None]:
        """
        Prepare temporary files for snapshot and migration operations.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.

        Yields
        ------
        None
            Keep the connection open until the test finishes.
        """
        self.root = tmp_path
        self.file = tmp_path / 'knowledge base.modeldb'
        self.out = tmp_path / 'upgrade test.modeldb'
        if self.snapshot is not None:
            self.file.write_bytes(self.snapshot.read_bytes())
        with Database(self.file, create=self.snapshot is None) as self.db:
            if self.snapshot is None:
                self.first = self.db.load(ROUTES)
            yield


# !SECTION
