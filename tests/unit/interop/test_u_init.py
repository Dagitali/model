"""
:mod:`tests.unit.interop.test_u_init` module.

Check public Lean exports without RDF dependencies.
"""

import subprocess
import sys
from typing import Self

from tests import EXAMPLES

# SECTION: TESTS


class TestInterop:
    """Keep the Lean adapter independent of RDF imports."""

    def test_lean_without_rdflib(self: Self) -> None:
        """Translate a MODEL ontology in a fresh interpreter without RDFLib."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                """
import sys
from pathlib import Path

sys.modules['rdflib'] = None
import modellang_core as model
from modellang_core.interop import lean

assert model.export_lean is lean.export_lean
assert model.import_lean is lean.import_lean
assert model.lean_roundtrip is lean.roundtrip
assert model.verify_lean is lean.verify_lean
path = Path(sys.argv[1])
code = model.export_lean(path.read_text(encoding='utf8'), path)
assert model.import_lean(code)
""",
                EXAMPLES / 'lean/shapes.model',
            ],
            check=True,
        )


# !SECTION
