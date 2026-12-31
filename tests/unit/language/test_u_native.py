"""
:mod:`tests.unit.language.test_u_native` module.

Compile a single native body without linking a project.
"""

from typing import Self

from modellang_core.language.native import compile_native
from modellang_core.language.records import Facts

# SECTION: TESTS


class TestNative:
    """Compile a single native body without linking a project."""

    def test_lines(self: Self) -> None:
        """Preserve blank lines in a native premise location."""
        _, facts, _, _ = compile_native('ontology: T\n\nfacts:\n  - A is_a B\n')
        assert isinstance(facts, Facts)
        assert facts[('isa', 'A', 'B')] == 'fact line 4'


# !SECTION
