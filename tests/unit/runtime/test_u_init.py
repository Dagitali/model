"""
:mod:`tests.unit.runtime.test_u_init` module.

Keep runtime startup independent of client adapters.
"""

from typing import Self

from modellang_core import runtime

# SECTION: TESTS


class TestRuntime:
    """Keep runtime startup independent of client adapters."""

    def test_namespace(self: Self) -> None:
        """Leave the public runner on the root package."""
        assert not hasattr(runtime, 'run')


# !SECTION
