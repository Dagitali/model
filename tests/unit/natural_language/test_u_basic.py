"""
:mod:`tests.unit.natural_language.test_u_basic` module.

Keep public English codecs independent of command dispatch.
"""

from typing import Self

from modellang_core import decode, encode
from modellang_core.natural_language import basic

# SECTION: TESTS


class TestBasic:
    """Keep public English codecs independent of command dispatch."""

    def test_exports(self: Self) -> None:
        """Export both codec functions directly from their implementation."""
        assert decode is basic.decode
        assert encode is basic.encode


# !SECTION
