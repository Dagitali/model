"""
:mod:`tests.unit.reasoning.test_u_routing` module.

Check engine selection independently of parsing and evaluation.
"""

from typing import Self

import pytest

from modellang_core import v1
from modellang_core.contracts import SDKError
from modellang_core.reasoning import execution
from modellang_core.reasoning.routing import Request

# SECTION: TESTS


class TestRouting:
    """Check precedence, stable order, and explicit constraints."""

    @pytest.mark.parametrize(
        ('request_data', 'engines'),
        [
            (Request('prove', 'A is_a B'), ['logic']),
            (Request('select', '?x where ?x knows A'), ['logic']),
            (Request('prove', 'A knows B'), ['modal']),
            (Request('prove', 'A knows B', engine='logic'), ['logic']),
            (Request('evaluate', 'probability(Student(A) and B)'), ['probability']),
            (Request('prove', 'degree(Warm or Hot, 24) = 1'), ['fuzzy']),
            (Request('prove', 'Sunny', world='Clear'), ['modal']),
            (Request('evaluate', 'degree(Warm, 24)'), ['fuzzy']),
            (
                Request('prove', 'probability(A) + entropy(B) = probability(C)'),
                ['probability', 'information'],
            ),
            (
                Request('evaluate', 'effect(A, B on C) + entropy(B)'),
                ['causal', 'information'],
            ),
        ],
    )
    def test_engines(
        self: Self,
        request_data: Request,
        engines: list[str],
    ) -> None:
        """
        Report each required engine once in first-use order.

        Parameters
        ----------
        request_data : Request
            Unevaluated operation.
        engines : list of str
            Expected execution order.
        """
        assert request_data.route() == engines

    def test_imports(self: Self) -> None:
        """Preserve request identity and catchable SDK errors."""
        assert execution.Request is Request
        assert execution.SDKError is v1.SDKError is SDKError

    def test_mismatch(self: Self) -> None:
        """Reject incompatible engines before parsing an invalid ontology."""
        with pytest.raises(SDKError) as failure:
            v1.infer('evaluate', 'entropy(A)', source='bad', engine='logic')
        assert failure.value.as_dict() == {
            'code': 'ENGINE_MISMATCH',
            'message': 'requested logic, expression requires information',
        }

    @pytest.mark.parametrize(
        ('query', 'message'),
        [
            (
                Request('select', '?x where probability(A) = 1'),
                'select requires a classical query',
            ),
            (
                Request('prove', 'necessarily probability(A) = 1'),
                'use separate requests for numeric comparisons and logical claims',
            ),
            (
                Request('prove', 'degree(Warm, 20) = 1 and A'),
                'use separate requests for numeric comparisons and logical claims',
            ),
            (
                Request('prove', 'probability(A) = degree(Warm, 20)'),
                'membership and probability require separate expressions',
            ),
            (
                Request('evaluate', 'probability(probability(A))'),
                'numeric calls cannot be nested',
            ),
            (
                Request('evaluate', 'probability(A)', world='Here'),
                'world applies only to a modal proof',
            ),
        ],
    )
    def test_profile_mismatch(
        self: Self,
        query: Request,
        message: str,
    ) -> None:
        """
        Reject unsupported combinations before loading premises.

        Parameters
        ----------
        query : Request
            Request spanning incompatible reasoning profiles.
        message : str
            Diagnostic for the incompatible combination.
        """
        with pytest.raises(SDKError) as failure:
            query.route()
        assert failure.value.as_dict() == {
            'code': 'ENGINE_MISMATCH',
            'message': message,
        }


# !SECTION
