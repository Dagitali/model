"""
:mod:`tests.e2e.test_e_installation` module.

Check the installed CLI and typed SDK in clean, isolated environments.
"""

import os
from pathlib import Path

from tools.test_dist import smoke

# SECTION: TESTS


def test_installed_distributions() -> None:
    """Install both archives and exercise the client outside the checkout."""
    smoke(Path(os.environ.get('PYTHON_DIST_DIR', 'dist')), check_types=True)


# !SECTION
