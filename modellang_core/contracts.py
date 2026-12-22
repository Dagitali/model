"""Structured SDK v1 results shared by Python and JSON Lines clients."""

from typing import Literal, TypedDict

Operation = Literal['prove', 'select', 'evaluate']


class AskResult(TypedDict):
    """Entailment verdict and its human-readable explanation."""

    ontology: str
    status: str
    explanation: str


class CheckResult(TypedDict):
    """Counts from a successful consistency check."""

    ontology: str
    valid: Literal[True]
    facts: int
    rules: int


class SelectResult(TypedDict):
    """Ordered variable names and matching rows of MODEL tokens."""

    ontology: str
    columns: list[str]
    rows: list[list[str]]


class _Trace(TypedDict):
    """Evidence produced by a numeric engine."""

    method: str
    expression: str
    trace: list[dict[str, object]]


class Evaluation(_Trace, total=False):
    """A comparison status or a computed value."""

    status: str
    value: str


class _Inference(TypedDict):
    """Fields shared by all inference operations."""

    ontology: str
    operation: Operation
    expression: str
    engines: list[str]
    status: str
    method: str
    evidence: list[dict[str, object]]


class InferResult(_Inference, total=False):
    """An inference with optional numeric value or projected bindings."""

    value: str
    columns: list[str]
    rows: list[list[str]]
