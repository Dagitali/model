"""
:mod:`tests.unit.distribution.test_u_packages` module.

Test package documentation and project-local path containment.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Self
from unittest.mock import create_autospec

import pytest

from modellang_core.distribution import packages
from tests.support.workspace import WorkspaceSuite

# SECTION: TESTS


class TestPackageDocs:
    """Check the documentation generator's input contract."""

    def test_plain_facts(self: Self) -> None:
        """Report missing declaration metadata before writing documentation."""
        project = create_autospec(packages.Project, instance=True)
        project.check.return_value = ('Lesson', {}, [], [])
        with pytest.raises(ValueError, match='native ontology declarations'):
            packages.docs(project)


class TestPackagePaths(WorkspaceSuite):
    """Exercise package paths."""

    def test_parent_traversal(self: Self) -> None:
        """Keep package members inside the isolated installation root."""
        safe: Callable[[Path, str], Path] = packages.safe
        with pytest.raises(ValueError, match='unsafe path'):
            safe(self.root, 'lib/../outside.model')
        assert safe(self.root, 'lib/item.model') == self.root / 'lib/item.model'


# !SECTION
