"""
:mod:`tests.unit.storage.test_u_init` module.

Check the storage namespace.
"""

import subprocess
import sys
from typing import Self

# SECTION: TESTS


class TestStorage:
    """Keep storage separate from the storage initializer."""

    def test_namespace(self: Self) -> None:
        """Import the namespace without loading database or query code."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                'import sys, modellang_core.storage as package; '
                'assert not any(name.startswith(package.__name__ + ".") for name in sys.modules)',
            ],
            check=True,
        )


# !SECTION
