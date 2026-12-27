"""
:mod:`tests.unit.math.test_u_sequences` module.

Check candidate patterns without executing a discovery query.
"""

from typing import Self

from modellang_core.math.sequences import SequenceConfig, patterns

# SECTION: TESTS


class TestSequencePatterns:
    """Distinguish predictions from proven recurrences."""

    def test_exact_ratio(self: Self) -> None:
        """Keep a nonintegral ratio exact and label its finite support."""
        config = SequenceConfig(values=[27, 9, 3, 1], methods=['recurrence'])
        (row,) = patterns('Thirds', config)
        assert row['prediction'] == '1/3'
        assert row['status'] == 'SUPPORTED'
        assert row['support'] == 4


# !SECTION
