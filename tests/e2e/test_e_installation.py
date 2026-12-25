"""
:mod:`tests.e2e.test_e_installation` module.

Check the installed CLI and typed SDK in clean, isolated environments.
"""

import os
from pathlib import Path
from typing import Self

from tools.test_dist import smoke

# SECTION: TESTS


class TestInstallation:
    """Verify the installed command and typed client."""

    def test_installed_distributions(self: Self) -> None:
        """Test both archive installs and the client outside the checkout."""
        smoke(Path(os.environ.get('PYTHON_DIST_DIR', 'dist')), check_types=True)


# !SECTION
