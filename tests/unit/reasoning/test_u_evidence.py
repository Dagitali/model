"""
:mod:`tests.unit.reasoning.test_u_evidence` module.

Check engine evidence without running a solver.
"""

from typing import Self

from modellang_core.reasoning import evidence, execution

# SECTION: TESTS


class TestEvidence:
    """Preserve status, trace order, and optional SDK fields."""

    def test_empty_projection(self: Self) -> None:
        """Keep zero matches distinct from an omitted projection."""
        result = evidence.logical(
            ('T', 'select', '?x where ?x is_a A', ['logic']),
            {'ontology': 'T', 'columns': ['?x'], 'rows': []},
        ).export()
        assert result['evidence'] == [{'matches': 0}]
        assert result['rows'] == []
        assert 'value' not in result
        assert evidence.render(result).splitlines()[1] == '?x'

    def test_imports(self: Self) -> None:
        """Preserve the existing result and rendering imports."""
        assert execution.Result is evidence.Result
        assert execution.render is evidence.render

    def test_modal_timeout(self: Self) -> None:
        """Keep the modal engine's uncertainty and original record intact."""
        answer: dict[str, object] = {'status': 'UNKNOWN', 'reason': 'timeout'}
        result = evidence.modal(('T', 'prove', 'Sunny', ['modal']), answer)
        assert result.status == 'UNKNOWN'
        assert result.evidence == [{'reason': 'timeout'}]
        assert answer == {'status': 'UNKNOWN', 'reason': 'timeout'}
        assert 'timeout' in evidence.render(result.export())

    def test_numeric_trace(self: Self) -> None:
        """Isolate exported evidence from subsequent client mutations."""
        expr = 'entropy(Y) = probability(X)'
        result = evidence.numeric(
            ('T', 'prove', expr, ['information', 'probability']),
            {
                'expression': expr,
                'method': 'exact',
                'status': 'REFUTED',
                'trace': [{'unit': 'bits'}, {'mass': '1/2'}],
            },
        )
        payload = result.export()
        assert payload['status'] == 'REFUTED'
        assert payload['method'] == 'exact combined expression'
        assert 'value' not in payload
        payload['evidence'][0].clear()
        assert result.evidence == [{'unit': 'bits'}, {'mass': '1/2'}]


# !SECTION
