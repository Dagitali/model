"""
:mod:`modellang_core.language.results` module.

Describe the optional outputs of domain readers.
"""

from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..math.category import Category
    from ..science.meteorology import Reading
    from ..science.physics import Quantity
    from ..tech.computer_science import Run

# SECTION: CLASSES


class DomainResults:
    """Describe optional domain outputs shared by modules and linked facts."""

    categories: dict[str, Category]
    search_runs: dict[str, Run]
    astronomy: dict[str, str]
    weather: dict[str, Reading]
    geology_results: dict[str, str]
    geology_ages: dict[str, tuple[Fraction, Fraction]]
    chemistry_results: dict[str, str]
    physics_symbols: dict[str, Quantity] | None
    physics_results: dict[str, str]


# !SECTION
