"""
:mod:`modellang_core.reasoning.execution` module.

Execute routed inference requests for the CLI, REPL, and SDK v1.
"""

import re
from pathlib import Path

from ..client_requests import sdk_errors
from ..contracts import AskResult, SelectResult
from ..contracts import SDKError as SDKError
from ..execution import bind, project
from ..language.records import Facts
from ..language.validation import checked, prepare
from ..logic import fuzzy, modal
from ..logic.formulas import Parser
from ..math import probability
from . import evidence
from .answers import answer
from .evidence import Result as Result
from .routing import Request as Request

# SECTION: PROTECTED FUNCTIONS


def _logic(
    text: str,
    path: Path | None,
    method: str,
    arg: str,
) -> AskResult | SelectResult:
    """
    Evaluate a ground question, logical formula, or projection.

    Parameters
    ----------
    text : str
        Ontology source.
    path : Path, optional
        Location for resolving imports.
    method : str
        Ask or select operation.
    arg : str
        Expression submitted to the REPL binder.

    Returns
    -------
    AskResult or SelectResult
        Verdict and explanation or projected bindings.

    Raises
    ------
    ValueError
        If the question cannot be resolved against the ontology.
    """
    try:
        prepared, request = bind(
            text,
            'prove' if method == 'ask' else 'select',
            arg,
            path,
        )
    except ValueError:
        # Keep native ground questions on their existing evidence path.
        if method != 'ask':
            raise
        prepared = prepare(text, path)
        name, facts, _, _ = prepared.program
        prover = prepared.prover
        if not prover or not isinstance(facts, Facts):
            raise
        if not (
            'propositions' in facts.schema or 'predicate_types' in facts.schema
        ) and not re.search(
            r'[∀∃(=≠]|\b(?:true|false|forall|exists)\b',
            arg,
        ):
            raise
        parser = Parser(arg, facts.module, facts.signatures)
        tree = parser.parse()
        status, detail = prover.verdict(prover.formula(tree, {}))
        return {
            'ontology': name,
            'status': 'DISPROVED' if status == 'REFUTED' else status,
            'explanation': detail,
        }
    program = prepared.program
    name = program[0]
    if request[0] != 'select':
        status, explanation = answer(program, request)
        return {'ontology': name, 'status': status, 'explanation': explanation}
    cols, body = request[1]
    rows = project(cols, body, prepared.index, prepared.prover)
    return {
        'ontology': name,
        'columns': list(cols),
        'rows': [list(row) for row in rows],
    }


# !SECTION


# SECTION: FUNCTIONS


def execute(
    request: Request,
    text: str,
    path: Path | None = None,
) -> Result:
    """
    Evaluate one request against a supplied ontology.

    Parameters
    ----------
    request : Request
        Operation, expression, and engine constraints.
    text : str
        Ontology contents.
    path : Path, optional
        Origin used for imports and diagnostic locations.

    Returns
    -------
    Result
        Native status and supporting evidence.

    Raises
    ------
    SDKError
        If routing, validation, or evaluation fails.
    """
    engines = request.route()
    op, s = request.operation, request.expression.strip()
    proof = op == 'prove'
    with sdk_errors(text, path):
        if engines == ['logic']:
            logical = _logic(text, path, 'ask' if proof else 'select', s)
            return evidence.logical((logical['ontology'], op, s, engines), logical)
        name, facts, _, _ = checked(text, path)
        head = (name, op, s, engines)
        schema = getattr(facts, 'schema', {})
        scope = schema.get('namespace', name)
        if engines == ['modal']:
            frame = schema.get('modal', {}).get(scope)
            if not frame:
                raise SDKError('MISSING_CONTEXT', 'a modal frame is required')
            modal_data = modal.query(frame, request.world or frame['actual'], s)
            return evidence.modal(head, modal_data)
        if engines == ['fuzzy']:
            data = schema.get('fuzzy', {}).get(scope)
            if not data:
                raise SDKError('MISSING_CONTEXT', 'a fuzzy block is required')
            raw = fuzzy.result(data['sets'], s, proof)
        else:
            if scope not in schema.get('probability', {}):
                if (
                    proof
                    and engines == ['probability']
                    and not schema.get('modal', {}).get(scope)
                ):
                    engine = probability.Engine(
                        dict(weights={}, variables={}, bayesian={}),
                        None,
                    )
                else:
                    raise SDKError('MISSING_CONTEXT', 'a probability model is required')
            else:
                engine = probability.engine(schema, scope)
            raw = engine.result(s, proof)
        return evidence.numeric(head, raw)


# !SECTION
