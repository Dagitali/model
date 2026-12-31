"""
:mod:`tests.unit.language.test_u_module_syntax` module.

Check single-file parsing before following imports or binding names.
"""

from typing import Self

import pytest

from modellang_core.language import module_syntax, resolution

# SECTION: TESTS


class TestModuleSyntax:
    """Preserve section boundaries and deferred name resolution."""

    def test_deferred_import(self: Self) -> None:
        """Retain source positions without resolving the import."""
        source = (
            'ontology: T\nversion: 1\nimports:\n  lib: missing.model\n'
            'facts:\n  - Tile is_a lib.Shape\n'
        )
        assert resolution.split is module_syntax.split
        module, blocks = module_syntax.split(source)
        assert module.source == source
        assert blocks['imports'].children[0].line == 4
        assert module.imports == module.symbols == {}
        assert module.program[1][('isa', 'Tile', 'lib.Shape')] == 'fact line 6'

    def test_native_location(self: Self) -> None:
        """Keep the native fact line when earlier sections are removed."""
        source = 'ontology: T\nversion: 1\nimports:\n  lib: x.model\nfacts:\n  - ???'
        with pytest.raises(ValueError, match='line 6: invalid atom'):
            module_syntax.split(source)


# !SECTION
