"""
:mod:`tests.unit.test_u_workbench` module.

Test revision checks for interactive editor actions.
"""

from typing import Self
from unittest.mock import Mock

import pytest

from modellang_core.workbench import Workbench

# SECTION: TESTS


class TestWorkbenchRevisions:
    """Exercise workbench revisions."""

    def test_stale_document(self: Self) -> None:
        """Reject an outdated editor revision before opening a proof."""
        bench = Workbench()
        with pytest.raises(ValueError, match='document changed'):
            bench.request('proof', Mock(), {'textDocument': {'version': 1}}, 2)
        assert not bench.sessions


# !SECTION
