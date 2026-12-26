"""
:mod:`modellang_core.contracts` module.

Structured SDK v1 results shared by Python and JSON Lines clients.
"""

from typing import Literal, TypedDict

# SECTION: TYPE ALIASES


Operation = Literal['prove', 'select', 'evaluate']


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


# !SECTION


# SECTION: ERRORS


class SDKError(ValueError):
    """A request or model diagnostic with a stable machine-readable code."""

    def __init__(
        self: 'SDKError',
        code: str,
        message: str,
        **details: object,
    ) -> None:
        """
        Preserve a machine-readable failure with its context.

        Parameters
        ----------
        code : str
            Stable SDK diagnostic identifier.
        message : str
            Readable failure description.
        **details : object
            Additional fields such as source coordinates.
        """
        super().__init__(message)
        self.code = code
        self.details = details

    def as_dict(
        self: 'SDKError',
    ) -> dict[str, object]:
        """
        Serialize the diagnostic for the wire protocol.

        Returns
        -------
        dict
            Code, message, and available context.
        """
        return {'code': self.code, 'message': str(self), **self.details}


# !SECTION
