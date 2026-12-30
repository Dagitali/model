"""
:mod:`tests.integration.ontology.test_i_standard_library` module.

Check standard dictionary lookups through the CLI.
"""

from typing import Self

from modellang_core.ontology import STD
from tests.support.cli import cli_error, invoke_json

# SECTION: TESTS


class TestStandardLibrary:
    """Check standard dictionary lookups through the CLI."""

    def test_definition(self: Self) -> None:
        """Disambiguate a name and follow the selected source location."""
        error = cli_error('dictionary', '--define', 'square')
        assert 'StdAlgebra.square' in error and 'StdGeometry.Square' in error
        (term,) = invoke_json(
            list,
            'dictionary',
            '--define',
            'StdGeometry.Square',
            '--json',
        )
        path = STD / 'geometry.model'
        assert term['path'] == str(path)
        assert (
            path.read_text(encoding='utf8').splitlines()[term['line'] - 1]
            == term['declaration']
        )


# !SECTION
