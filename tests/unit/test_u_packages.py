"""
:mod:`tests.unit.test_u_packages` module.

Test containment of project-local package paths.
"""

from pathlib import Path
from typing import Self

import pytest

from modellang_core.packages import safe

# SECTION: TESTS


class TestPackagePaths:
    """Exercise package paths."""

    def test_parent_traversal(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Keep package members inside the installation root.

        Parameters
        ----------
        tmp_path : Path
            Directory isolated to this test.
        """
        with pytest.raises(ValueError, match='unsafe path'):
            safe(tmp_path, 'lib/../outside.model')
        assert safe(tmp_path, 'lib/item.model') == tmp_path / 'lib/item.model'


# !SECTION
