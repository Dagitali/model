"""
:mod:`tests.unit.test_u_packages` module.

Test containment of project-local package paths.
"""

from typing import Self

import pytest

from modellang_core.packages import safe
from tests.support.workspace import WorkspaceSuite

# SECTION: TESTS


class TestPackagePaths(WorkspaceSuite):
    """Exercise package paths."""

    def test_parent_traversal(self: Self) -> None:
        """Keep package members inside the isolated installation root."""
        with pytest.raises(ValueError, match='unsafe path'):
            safe(self.root, 'lib/../outside.model')
        assert safe(self.root, 'lib/item.model') == self.root / 'lib/item.model'


# !SECTION
