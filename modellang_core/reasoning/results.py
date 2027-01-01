"""
:mod:`modellang_core.reasoning.results` module.

Define operation names and result records shared by reasoning clients.
"""

from typing import Literal, TypedDict

# SECTION: TYPE ALIASES


Operation = Literal['prove', 'select', 'evaluate']


# !SECTION


# SECTION: PROTECTED TYPED DICTIONARIES


class _Inference(TypedDict):
    """
    Fields shared by all inference operations.

    Attributes
    ----------
    ontology : str
        Name declared by the entry ontology.
    operation : Operation
        Requested inference operation.
    expression : str
        Expression submitted for evaluation.
    engines : list[str]
        Reasoning engines involved in the request.
    status : str
        Verdict or calculation status.
    method : str
        Procedure used to obtain the result.
    evidence : list[dict[str, object]]
        Records supporting the reported outcome.
    """

    ontology: str
    operation: Operation
    expression: str
    engines: list[str]
    status: str
    method: str
    evidence: list[dict[str, object]]


# !SECTION


# SECTION: TYPED DICTIONARIES


class AskResult(TypedDict):
    """
    Entailment verdict and its human-readable explanation.

    Attributes
    ----------
    ontology : str
        Name declared by the entry ontology.
    status : str
        Verdict or calculation status.
    explanation : str
        Human-readable grounds for the verdict.
    """

    ontology: str
    status: str
    explanation: str


class InferResult(_Inference, total=False):
    """
    An inference with optional numeric value or projected bindings.

    Attributes
    ----------
    value : str
        Computed value in its external string representation.
    columns : list[str]
        Projected variable names in result order.
    rows : list[list[str]]
        Matching MODEL tokens in column order.
    """

    value: str
    columns: list[str]
    rows: list[list[str]]


class SelectResult(TypedDict):
    """
    Ordered variable names and matching rows of MODEL tokens.

    Attributes
    ----------
    ontology : str
        Name declared by the entry ontology.
    columns : list[str]
        Projected variable names in result order.
    rows : list[list[str]]
        Matching MODEL tokens in column order.
    """

    ontology: str
    columns: list[str]
    rows: list[list[str]]


# !SECTION
