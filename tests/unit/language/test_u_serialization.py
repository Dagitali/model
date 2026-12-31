"""
:mod:`tests.unit.language.test_u_serialization` module.

Render a program independently of native compilation.
"""

from typing import Self

from modellang_core.language.serialization import render

# SECTION: TESTS


class TestSerialization:
    """Render a program independently of native compilation."""

    def test_header(self: Self) -> None:
        """Omit implicit declarations when rendering a module body."""
        program = ('Demo', {}, [], [])
        assert render(program, implicit=False) == 'ontology: Demo'
        assert render(program).splitlines()[:3] == [
            'ontology: Demo',
            'version: 1',
            'declarations: implicit',
        ]


# !SECTION
