"""
:mod:`tests.unit.cli.test_u_guide` module.

Check published language topics and cross-references.
"""

from typing import Self

from modellang_core.cli.guide import TOPICS, topic

# SECTION: TESTS


class TestGuide:
    """Keep language topics separate from proposed commands."""

    def test_topics(self: Self) -> None:
        """Every related entry must be published."""
        assert set(TOPICS) == {
            'logic',
            'mathematics',
            'ontology',
            'contracts',
            'proofs',
            'inference',
            'diagnostics',
        }
        for name, item in TOPICS.items():
            assert set(item.related) <= TOPICS.keys()
            assert topic(name)['grammar']


# !SECTION
