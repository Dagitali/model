"""
:mod:`tests.unit.language.test_u_results` module.

Preserve domain results when linking the entry module.
"""

from typing import Self

from modellang_core import parse
from modellang_core.language.records import typed_facts
from tests import EXAMPLES

# SECTION: TESTS


class TestResults:
    """Preserve domain results when linking the entry module."""

    def test_physics(self: Self) -> None:
        """Keep the entry's evaluated equations available to clients."""
        path = EXAMPLES / 'sciences/physics.model'
        facts = typed_facts(
            parse(path.read_text(encoding='utf8'), path)[1],
            'missing module',
        )
        assert facts.physics_results == facts.module.physics_results
        assert 'momentum' in facts.physics_results


# !SECTION
