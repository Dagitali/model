"""
:mod:`tests.unit.discovery.test_u_init` module.

Check the public discovery entry point.
"""

from typing import Self

import modellang_core
from modellang_core.discovery.analysis import analyze

# SECTION: TESTS


class TestDiscoveryExports:
    """Preserve public access to the source analyzer."""

    def test_identity(self: Self) -> None:
        """Resolve the root export directly to the implementation."""
        assert modellang_core.discover is analyze


# !SECTION
