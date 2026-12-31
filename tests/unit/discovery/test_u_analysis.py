"""
:mod:`tests.unit.discovery.test_u_analysis` module.

Check discovery question handling.
"""

from typing import Self

import pytest

from modellang_core.discovery.analysis import analyze
from tests.support.discovery import OPEN_WORLD

# SECTION: TESTS


class TestAnalysis:
    """Reject invalid class selections before checking goals."""

    def test_repeated_class(self: Self) -> None:
        """Two mentions of one class do not make a comparison."""
        with pytest.raises(ValueError, match='name at least two classes'):
            analyze(
                OPEN_WORLD,
                question='What relationships can you discover between A and A?',
            )


# !SECTION
