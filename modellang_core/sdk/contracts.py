"""
:mod:`modellang_core.sdk.contracts` module.

Expose shared result records alongside the SDK consistency check response.
"""

from typing import Literal, TypedDict

from ..language.results import Evaluation
from ..reasoning.results import AskResult, InferResult, Operation, SelectResult
from ..reasoning.validation import SDKError

# SECTION: EXPORTS / PACKAGE API


__all__ = [
    'AskResult',
    'CheckResult',
    'Evaluation',
    'InferResult',
    'Operation',
    'SDKError',
    'SelectResult',
]


# !SECTION


# SECTION: TYPED DICTIONARIES


class CheckResult(TypedDict):
    """
    Counts from a successful consistency check.

    Attributes
    ----------
    ontology : str
        Name declared by the entry ontology.
    valid : Literal[True]
        Successful validation indicator.
    facts : int
        Number of ground facts in the checked program.
    rules : int
        Number of rules in the checked program.
    """

    ontology: str
    valid: Literal[True]
    facts: int
    rules: int


# !SECTION
