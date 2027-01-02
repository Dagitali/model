"""
:mod:`modellang_core.language.results` module.

Describe numeric evaluations and the optional outputs of domain readers.
"""

from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..math.category import Category
    from ..science.meteorology import Reading
    from ..science.physics import Quantity
    from ..tech.computer_science import Run

# SECTION: PROTECTED TYPED DICTIONARIES


class _Trace(TypedDict):
    """
    Evidence produced by a numeric engine.

    Attributes
    ----------
    method : str
        Procedure used to obtain the result.
    expression : str
        Expression submitted for evaluation.
    trace : list[dict[str, object]]
        Ordered calculation steps.
    """

    method: str
    expression: str
    trace: list[dict[str, object]]


# !SECTION


# SECTION: TYPED DICTIONARIES


class Evaluation(_Trace, total=False):
    """
    A comparison status or a computed value.

    Attributes
    ----------
    status : str
        Verdict or calculation status.
    value : str
        Computed value in its external string representation.
    """

    status: str
    value: str


# !SECTION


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
