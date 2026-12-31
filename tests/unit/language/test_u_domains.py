"""
:mod:`tests.unit.language.test_u_domains` module.

Register domain sections before resolving imported names.
"""

from typing import Self

from modellang_core.language.domains import register
from modellang_core.language.module_syntax import split
from tests import EXAMPLES

# SECTION: TESTS


class TestDomains:
    """Register domain sections before resolving imported names."""

    def test_physics(self: Self) -> None:
        """Read dimensional equations before following standard imports."""
        source = (EXAMPLES / 'sciences/physics.model').read_text(encoding='utf8')
        module, blocks = split(source)
        register(module, blocks)
        assert not module.imports
        assert set(module.physics_results) == {
            'second_law',
            'momentum',
            'kinetic_energy',
        }


# !SECTION
