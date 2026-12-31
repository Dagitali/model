"""
:mod:`tests.unit.language.test_u_records` module.

Keep parser metadata separate from the values it describes.
"""

from typing import Self

from modellang_core.language.records import Selection

# SECTION: TESTS


class TestRecords:
    """Keep parser metadata separate from the values it describes."""

    def test_projection(self: Self) -> None:
        """Project the same query under two independent labels."""
        columns = ('?x',)
        body = (('isa', '?x', 'Tile'),)
        first = Selection(columns, body, 'first')
        second = Selection(columns, body, 'second')
        assert first == second == (columns, body)
        assert (first.label, second.label) == ('first', 'second')


# !SECTION
