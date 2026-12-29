"""
:mod:`tests.unit.natural_language.test_u_semantics` module.

Test directionality in normalized class relationships.
"""

from collections.abc import Callable
from typing import Self

from modellang_core.natural_language import semantics

# SECTION: TESTS


class TestSemanticNormalization:
    """Exercise semantic normalization."""

    def test_class_relationships(self: Self) -> None:
        """Normalize overlap and exclusion while preserving inclusion order."""
        canonical: Callable[[tuple[str, ...]], tuple[str, ...]] = semantics.canonical
        for mode in ('some', 'none'):
            assert canonical((mode, 'B', 'isa', 'A')) == (mode, 'A', 'isa', 'B')
        assert canonical(('some', 'B', 'owns', 'A')) == ('some', 'B', 'owns', 'A')
        assert canonical(('all', 'B', 'isa', 'A')) == ('all', 'B', 'isa', 'A')


# !SECTION
