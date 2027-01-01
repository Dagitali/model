"""
:mod:`tests.unit.reasoning.test_u_results` module.

Test required fields in reasoning result types.
"""

from typing import Self

from modellang_core.reasoning.results import SelectResult

# SECTION: TESTS


class TestReasoningContracts:
    """Exercise reasoning contracts."""

    def test_select_result(self: Self) -> None:
        """Keep the projection fields required."""
        assert SelectResult.__required_keys__ == {
            'ontology',
            'columns',
            'rows',
        }
        assert not SelectResult.__optional_keys__


# !SECTION
