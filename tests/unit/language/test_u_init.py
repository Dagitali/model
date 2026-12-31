"""
:mod:`tests.unit.language.test_u_init` module.

Check the native language services exposed through the package and SDK.
"""

from typing import Self

from modellang_core import dump_ir, parse, serialize, v1
from modellang_core.language import syntax

# SECTION: TESTS


class TestLanguage:
    """Preserve parser and serializer identities across public entry points."""

    def test_exports(self: Self) -> None:
        """Keep both public interfaces bound to the native implementation."""
        assert parse is v1.parse is syntax.parse
        assert serialize is v1.serialize is syntax.serialize
        assert dump_ir is v1.dump_ir is syntax.dump_ir


# !SECTION
