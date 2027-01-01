"""
:mod:`tests.unit.presentation.test_u_init` module.

Check the dependency boundary for structured result formatters.
"""

import subprocess
import sys
from typing import Self

# SECTION: TESTS


class TestPresentation:
    """Check formatter imports in a fresh interpreter."""

    def test_isolation(self: Self) -> None:
        """Render atoms without loading reports or interactive clients."""
        script = """
import sys
from modellang_core.presentation import rendering
assert 'modellang_core.presentation.search' not in sys.modules
assert 'modellang_core.presentation.analogy' not in sys.modules
from modellang_core.presentation import analogy, explanations, search
from modellang_core.interop import lean_proofs
assert 'modellang_core.cli' not in sys.modules
assert 'modellang_core.interactive.repl' not in sys.modules
"""
        subprocess.run([sys.executable, '-c', script], check=True)


# !SECTION
