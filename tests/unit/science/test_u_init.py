"""
:mod:`tests.unit.science.test_u_init` module.

Check independent import of the science package.
"""

import subprocess
import sys
from typing import Self

# SECTION: TESTS


class TestScience:
    """Keep domain implementations lazy until explicitly requested."""

    def test_import(self: Self) -> None:
        """Avoid loading the element table or domain engines at startup."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                'import sys, modellang_core.science as package\n'
                'assert not any(name.startswith(package.__name__ + ".") '
                'for name in sys.modules)',
            ],
            check=True,
        )


# !SECTION
