"""
:mod:`tests.unit.language.test_u_signatures` module.

Resolve predicate signatures using only the supplied declarations.
"""

from typing import Self

import pytest

from modellang_core.language.module_syntax import split
from modellang_core.language.signatures import read_schema

# SECTION: TESTS


class TestSignatures:
    """Resolve predicate signatures using only the supplied declarations."""

    def test_imported_type(self: Self) -> None:
        """Retain the original line for an invalid attribute domain."""
        module, blocks = split(
            'ontology: T\nversion: 1\nattributes:\n  size:\n'
            '    domain: lib.Item\n    range: Natural\n',
        )
        with pytest.raises(ValueError, match='line 5: unknown import alias lib'):
            read_schema(module, blocks)


# !SECTION
