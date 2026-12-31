"""
:mod:`tests.integration.cli.test_i_main` module.

Check lazy command loading in a fresh interpreter.
"""

import subprocess
import sys
from typing import Self

from tests import ROOT

# SECTION: TESTS


class TestDispatch:
    """Resolve commands without loading unrelated CLI adapters."""

    def test_lazy_adapters(self: Self) -> None:
        """Import each adapter only when the registry selects it."""
        script = """
import sys
from modellang_core.cli import main
from modellang_core.cli.registry import command_module

adapters = {
    'analogy': 'analogy',
    'causal': 'causal',
    'db': 'database',
    'discover': 'discovery',
    'infer': 'reasoning',
    'si': 'si',
    'document': 'documents',
    'search': 'search',
    'self-test': 'selftest',
}
assert main(['--help']) == 0
assert 'modellang_core.cli.verification' not in sys.modules
for action, module in adapters.items():
    name = 'modellang_core.cli.' + module
    assert name not in sys.modules, name
    assert command_module(action).__name__ == name
"""
        subprocess.run([sys.executable, '-c', script], cwd=ROOT, check=True)


# !SECTION
