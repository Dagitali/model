"""
:mod:`tests.unit.interactive.test_u_repl` module.

Test restrictions on incremental workspace changes.
"""

from collections.abc import Callable
from typing import Self

import pytest

from modellang_core.interactive import repl

# SECTION: TESTS


class TestWorkspaceEdits:
    """Exercise workspace edits."""

    def test_header_edit(self: Self) -> None:
        """Require explicit replacement when changing the ontology name."""
        merge: Callable[[str, str], str] = repl.merge
        with pytest.raises(ValueError, match='use :replace'):
            merge('ontology: Old\n', 'ontology: New\n')


# !SECTION
