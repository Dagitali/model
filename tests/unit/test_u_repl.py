"""
:mod:`tests.unit.test_u_repl` module.

Test restrictions on incremental workspace changes.
"""

from typing import Self

import pytest

from modellang_core.repl import merge

# SECTION: TESTS


class TestWorkspaceEdits:
    """Exercise workspace edits."""

    def test_header_edit(self: Self) -> None:
        """Require explicit replacement when changing the ontology name."""
        with pytest.raises(ValueError, match='use :replace'):
            merge('ontology: Old\n', 'ontology: New\n')


# !SECTION
