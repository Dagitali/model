"""
:mod:`tests.unit.ontology.test_u_init` module.

Check the package locations of bundled ontology resources.
"""

from importlib.resources import files
from pathlib import Path
from typing import Self

from modellang_core.ontology import DEFAULT_VOCABULARY, STD

# SECTION: TESTS


class TestOntologyResources:
    """Keep resource locations independent of the working directory."""

    def test_resources(self: Self) -> None:
        """Resolve the standard library and default vocabulary at the root."""
        root = Path(str(files('modellang_core'))).resolve()
        assert STD == root / 'stdlib'
        assert (STD / 'geometry.model').is_file()
        assert DEFAULT_VOCABULARY == root / 'vocabulary.model'
        assert DEFAULT_VOCABULARY.is_file()


# !SECTION
