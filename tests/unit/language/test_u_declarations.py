"""
:mod:`tests.unit.language.test_u_declarations` module.

Check declaration binding independently of import file access.
"""

from typing import Self

import pytest

from modellang_core.language import declarations, resolution
from modellang_core.language.module_syntax import split

# SECTION: TESTS


class TestDeclarations:
    """Bind typed predicates against a supplied dependency."""

    def test_imported_domain(self: Self) -> None:
        """Resolve an alias to the dependency's declared namespace."""
        assert resolution.Module is declarations.Module
        assert resolution.Signature is declarations.Signature
        library, schema = split('ontology: Shapes\nversion: 1\nclasses:\n  - Tile\n')
        declarations.bind(library, schema)
        entry, blocks = split(
            'ontology: T\nversion: 1\nattributes:\n  sides:\n'
            '    domain: lib.Tile\n    range: Natural\n    cardinality: 1..4\n',
        )
        entry.imports['lib'] = library
        declarations.bind(entry, blocks)
        assert entry.signatures['T.sides'] == declarations.Signature(
            'attribute',
            'Shapes.Tile',
            'Natural',
            1,
            4,
        )

    def test_reserved_name(self: Self) -> None:
        """Defer a reserved class name error until declaration binding."""
        entry, blocks = split('ontology: T\nversion: 1\nclasses:\n  - Boolean\n')
        with pytest.raises(ValueError, match='invalid or reserved class name Boolean'):
            declarations.bind(entry, blocks)


# !SECTION
