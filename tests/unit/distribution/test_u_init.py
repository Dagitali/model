"""
:mod:`tests.unit.distribution.test_u_init` module.

Check the package management namespace.
"""

import subprocess
import sys
from typing import Self

# SECTION: TESTS


class TestDistribution:
    """Keep package management separate from the distribution initializer."""

    def test_namespace(self: Self) -> None:
        """Import the namespace without loading command or resolver code."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                'import sys, modellang_core.distribution as package; '
                'assert not any(name.startswith(package.__name__ + ".") for name in sys.modules)',
            ],
            check=True,
        )


# !SECTION
