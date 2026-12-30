"""
:mod:`tests.unit.editor.test_u_workbench` module.

Test revision checks for interactive editor actions.
"""

from collections.abc import Callable
from typing import Self
from unittest.mock import Mock

import pytest

from modellang_core.editor.workbench import Workbench

# SECTION: TESTS


class TestWorkbenchRevisions:
    """Exercise workbench revisions."""

    def test_stale_document(self: Self) -> None:
        """Reject an outdated editor revision before opening a proof."""
        create: Callable[[], Workbench] = Workbench
        bench = create()
        request: Callable[[str, Mock, dict[str, object], int], object] = bench.request
        with pytest.raises(ValueError, match='document changed'):
            request('proof', Mock(), {'textDocument': {'version': 1}}, 2)
        assert not bench.sessions


# !SECTION
