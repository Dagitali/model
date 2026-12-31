"""
:mod:`tests.unit.math.expressions.test_u_init` module.

Check the public parser import in a fresh interpreter.
"""

import subprocess
import sys
from typing import Self

# SECTION: TESTS


class TestExpressionPackage:
    """Exercise the public expression package in isolation."""

    def test_parser_import(self: Self) -> None:
        """Parse a literal without loading evaluation or validation."""
        subprocess.run(
            [
                sys.executable,
                '-c',
                """
import sys
from modellang_core.math.expressions import Expression
from modellang_core.math.expressions.parser import Expression as Parser
from modellang_core.language.resolution import Module

assert Expression is Parser
scope = Module('T', ('T', {}, [], []), '')
assert Expression('0.5', scope).parse() == ('literal', '0.5')
assert 'modellang_core.math.expressions.evaluation' not in sys.modules
assert 'modellang_core.math.expressions.validation' not in sys.modules
""",
            ],
            check=True,
        )


# !SECTION
