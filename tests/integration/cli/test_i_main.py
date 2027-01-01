"""
:mod:`tests.integration.cli.test_i_main` module.

Check lazy command loading in a fresh interpreter.
"""

import subprocess
import sys
from typing import Self

import pytest

from modellang_core.cli.main import dispatch_registered
from tests import ROOT

# SECTION: TESTS


class TestDispatch:
    """Resolve commands without loading unrelated CLI adapters."""

    def test_domain_imports(self: Self) -> None:
        """Load domain engines and evaluate a request without CLI modules."""
        script = """
import importlib
import pkgutil
import sys

for domain in ('logic', 'math', 'natural_language', 'science', 'tech'):
    package = importlib.import_module('modellang_core.' + domain)
    for item in pkgutil.walk_packages(package.__path__, package.__name__ + '.'):
        importlib.import_module(item.name)
from modellang_core.science.chemistry import evaluate
assert evaluate('count', 'H2O') == 'H=2, O=1'
from io import StringIO
from modellang_core.sdk.protocol import serve
output = StringIO()
serve(StringIO('{}\\n'), output)
assert output.getvalue()
assert 'modellang_core.cli' not in sys.modules
"""
        subprocess.run([sys.executable, '-c', script], cwd=ROOT, check=True)

    @pytest.mark.parametrize(
        'verb',
        [
            'analogy',
            'astronomy',
            'biology',
            'category',
            'chemistry',
            'computer-science',
            'db',
            'discover',
            'document',
            'equivalent',
            'fuzzy',
            'geology',
            'information',
            'meteorology',
            'modal',
            'physics',
            'probability',
            'search',
            'truth-table',
            'understand',
        ],
    )
    def test_command_usage(
        self: Self,
        verb: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Return help and usage errors without exiting the host interpreter.

        Parameters
        ----------
        verb : str
            Registered command requiring operands.
        capsys : pytest.CaptureFixture
            Capture each invocation independently.
        """
        usage = f'usage: model {verb} '
        assert dispatch_registered([verb, '--help']) == 0
        help_text = capsys.readouterr()
        assert usage in help_text.out and not help_text.err
        assert dispatch_registered([verb]) == 2
        error = capsys.readouterr()
        assert usage in error.err and not error.out

    def test_lazy_adapters(self: Self) -> None:
        """Import each adapter only when the registry selects it."""
        script = """
import sys
from modellang_core.cli import main
from modellang_core.cli.registry import command_module

adapters = {
    'analogy': 'analogy',
    'astronomy': 'astronomy',
    'biology': 'biology',
    'category': 'category',
    'causal': 'causal',
    'chemistry': 'chemistry',
    'computer-science': 'computer_science',
    'db': 'database',
    'discover': 'discovery',
    'document': 'documents',
    'fuzzy': 'fuzzy',
    'geology': 'geology',
    'infer': 'reasoning',
    'information': 'information',
    'meteorology': 'meteorology',
    'modal': 'modal',
    'physics': 'physics',
    'probability': 'probability',
    'sdk': 'sdk',
    'search': 'search',
    'self-test': 'selftest',
    'si': 'si',
    'truth-table': 'truth_tables',
    'understand': 'passages',
}
assert main(['--help']) == 0
assert 'modellang_core.cli.verification' not in sys.modules
assert 'modellang_core.cli.repl' not in sys.modules
assert 'modellang_core.interactive.repl' not in sys.modules
for action, module in adapters.items():
    name = 'modellang_core.cli.' + module
    assert name not in sys.modules, name
    assert command_module(action).__name__ == name
assert command_module("equivalent") is command_module("understand")
"""
        subprocess.run([sys.executable, '-c', script], cwd=ROOT, check=True)

    def test_lazy_shell(self: Self) -> None:
        """Start a session and resolve commands without loading the CLI."""
        script = """
import sys
from modellang_core import Repl

session = Repl()
session.feed(':help astronomy')
assert 'modellang_core.science.astronomy' not in sys.modules
session.feed(':astronomy convert 1 au to km')
assert 'modellang_core.science.astronomy' in sys.modules
assert 'modellang_core.science.meteorology' not in sys.modules
assert 'modellang_core.interactive.inference' not in sys.modules
session.feed(':infer --help')
assert 'modellang_core.interactive.inference' in sys.modules
assert 'modellang_core.cli' not in sys.modules
"""
        subprocess.run([sys.executable, '-c', script], cwd=ROOT, check=True)


# !SECTION
