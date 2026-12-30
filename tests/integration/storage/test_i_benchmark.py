"""
:mod:`tests.integration.storage.test_i_benchmark` module.

Check database benchmark behavior.
"""

from typing import Self

from tests.support.cli import invoke_json

# SECTION: TESTS


class TestBenchmark:
    """Exercise the database benchmark interface."""

    def test_benchmark(self: Self) -> None:
        """Cross-check the database benchmark."""
        stats = invoke_json(dict, 'db', 'benchmark', '--nodes', '10', '--repeat', '2')
        assert stats['derived'] == 45
        assert stats['incremental_processed'] < stats['rebuild_processed']


# !SECTION
