"""
:mod:`modellang_core.reasoning.evidence` module.

Adapt engine answers to SDK v1 evidence and human-readable reports.
"""

import json
from copy import deepcopy
from dataclasses import dataclass
from typing import cast

from ..language.results import Evaluation
from .results import AskResult, InferResult, Operation, SelectResult

# SECTION: TYPE ALIASES


type Header = tuple[str, Operation, str, list[str]]


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Result:
    """
    Engine evidence with fields specific to the requested operation.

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
    value : str or None
        Computed value in its external string representation.
    columns : list[str] or None
        Projected variable names in result order.
    rows : list[list[str]] or None
        Matching MODEL tokens in column order.
    """

    ontology: str
    operation: Operation
    expression: str
    engines: list[str]
    status: str
    method: str
    evidence: list[dict[str, object]]
    value: str | None = None
    columns: list[str] | None = None
    rows: list[list[str]] | None = None

    def export(
        self: 'Result',
    ) -> InferResult:
        """
        Export an inference without unused optional keys.

        Returns
        -------
        InferResult
            Wire fields, including empty projections when present.
        """
        data: InferResult = {
            'ontology': self.ontology,
            'operation': self.operation,
            'expression': self.expression,
            'engines': self.engines,
            'status': self.status,
            'method': self.method,
            'evidence': self.evidence,
        }
        if self.value is not None:
            data['value'] = self.value
        if self.columns is not None:
            data['columns'] = self.columns
        if self.rows is not None:
            data['rows'] = self.rows
        return deepcopy(data)


# !SECTION


# SECTION: FUNCTIONS


def logical(
    header: Header,
    answer: AskResult | SelectResult,
) -> Result:
    """
    Preserve the proof verdict or the complete projection, even if empty.

    Parameters
    ----------
    header : Header
        Ontology, operation, expression, and ordered engines.
    answer : AskResult or SelectResult
        Ground answer or projected bindings.

    Returns
    -------
    Result
        Entailment explanation or projection with its match count.
    """
    if 'rows' not in answer:
        return Result(
            *header,
            answer['status'],
            'logical entailment',
            [dict(explanation=answer['explanation'])],
        )
    projection = cast(SelectResult, answer)
    return Result(
        *header,
        'ANSWERED',
        'logical projection',
        [dict(matches=len(projection['rows']))],
        columns=projection['columns'],
        rows=projection['rows'],
    )


def modal(
    header: Header,
    answer: dict[str, object],
) -> Result:
    """
    Separate a modal verdict from its support without changing the answer.

    Parameters
    ----------
    header : Header
        Ontology, operation, expression, and ordered engines.
    answer : dict
        Modal result with support, countermodel, or uncertainty reason.

    Returns
    -------
    Result
        Verdict and remaining modal evidence.
    """
    details = answer.copy()
    return Result(*header, str(details.pop('status')), 'modal entailment', [details])


def numeric(
    header: Header,
    answer: Evaluation,
) -> Result:
    """
    Preserve calculation steps and distinguish comparisons from values.

    Parameters
    ----------
    header : Header
        Ontology, operation, expression, and ordered engines.
    answer : Evaluation
        Numeric comparison or evaluation returned by an engine.

    Returns
    -------
    Result
        Ordered evidence with a value only for evaluations.
    """
    _, operation, _, engines = header
    return Result(
        *header,
        answer.get('status', 'EVALUATED'),
        answer['method'] if len(engines) == 1 else 'exact combined expression',
        answer['trace'],
        value=None if operation == 'prove' else answer['value'],
    )


def render(
    result: InferResult,
) -> str:
    """
    Format the result for the CLI or REPL.

    Parameters
    ----------
    result : InferResult
        Exported inference including its evidence.

    Returns
    -------
    str
        Status, answer, method, and trace in display order.
    """
    label = result['status'] + ' [' + ', '.join(result['engines']) + ']'
    lines = [label + ' ' + result['expression']]
    if 'value' in result:
        lines[0] += ' = ' + result['value']
    if 'columns' in result:
        lines.extend(' | '.join(row) for row in [result['columns'], *result['rows']])
    lines.append('Method: ' + result['method'])
    for step in result['evidence']:
        lines.append(
            str(step.get('explanation') or json.dumps(step, ensure_ascii=False)),
        )
    return '\n'.join(lines)


# !SECTION
