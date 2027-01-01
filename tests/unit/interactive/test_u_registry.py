"""
:mod:`tests.unit.interactive.test_u_registry` module.

Resolve registered domain engines only when selected.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.interactive.registry import evaluate

# SECTION: TESTS


class TestRegistry:
    """Restrict module lookup to known domain names."""

    def test_unknown(self: Self) -> None:
        """Reject unregistered module names before importing anything."""
        with patch('modellang_core.interactive.registry.import_module') as load:
            with pytest.raises(KeyError):
                evaluate('science.astronomy', [])
            load.assert_not_called()


# !SECTION
