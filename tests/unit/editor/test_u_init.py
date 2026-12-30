"""
:mod:`tests.unit.editor.test_u_init` module.

Check that importing the editor leaves language services unloaded.
"""

import subprocess
import sys
from typing import Self

# SECTION: TESTS


class TestEditorInit:
    """Keep the editor namespace independent of the server."""

    def test_import(self: Self) -> None:
        """Import the editor namespace without starting the language server."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                'import sys, modellang_core.editor; '
                'assert "modellang_core.editor.server" not in sys.modules',
            ],
            check=True,
        )


# !SECTION
