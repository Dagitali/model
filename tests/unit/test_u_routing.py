"""
:mod:`tests.unit.test_u_routing` module.

Check engine selection independently of parsing and evaluation.
"""

from typing import Self

import pytest

from modellang_core import reasoning, v1
from modellang_core.contracts import SDKError
from modellang_core.routing import Request

# SECTION: TESTS


class TestRouting:
    """Check precedence, stable order, and explicit constraints."""

    @pytest.mark.parametrize(
        ('request_data', 'engines'),
        [
            (Request('prove', 'A is_a B'), ['logic']),
            (Request('select', '?x where ?x knows A'), ['logic']),
            (Request('prove', 'A knows B'), ['modal']),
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
        assert reasoning.Request is Request
        assert reasoning.SDKError is v1.SDKError is SDKError

    def test_mismatch(self: Self) -> None:
        """Reject incompatible engines before parsing an invalid ontology."""
        with pytest.raises(SDKError) as failure:
            v1.infer('evaluate', 'entropy(A)', source='bad', engine='logic')
        assert failure.value.as_dict() == {
            'code': 'ENGINE_MISMATCH',
            'message': 'requested logic, expression requires information',
        }


# !SECTION
