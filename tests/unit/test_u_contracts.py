"""
:mod:`tests.unit.test_u_contracts` module.

Test required fields in SDK result types.
"""

from typing import Self

from modellang_core.contracts import SelectResult

# SECTION: TESTS


class TestSDKContracts:
    """Exercise SDK contracts."""

    def test_select_result(self: Self) -> None:
        """Keep the required projection fields in the typed SDK contract."""
        assert SelectResult.__required_keys__ == {
            'ontology',
            'columns',
            'rows',
        }
        assert not SelectResult.__optional_keys__


# !SECTION
