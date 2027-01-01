"""
:mod:`tests.unit.sdk.test_u_init` module.

Check SDK startup in a fresh interpreter.
"""

import subprocess
import sys
from typing import Self

from tests import ROOT

# SECTION: TESTS


class TestStartup:
    """Keep SDK loading independent of engine and CLI startup."""

    def test_startup(self: Self) -> None:
        """Load the engine, SDK namespace, and Python API independently."""
        script = """
import sys
from modellang_core.reasoning import execution
from modellang_core.math import probability
assert 'modellang_core.sdk' not in sys.modules
assert 'modellang_core.contracts' not in sys.modules
from modellang_core import sdk
assert 'modellang_core.v1' not in sys.modules
assert not any(name.startswith('modellang_core.sdk.') for name in sys.modules)
from modellang_core import v1
assert 'modellang_core.sdk.protocol' not in sys.modules
assert 'modellang_core.cli' not in sys.modules
"""
        subprocess.run([sys.executable, '-c', script], cwd=ROOT, check=True)


# !SECTION
