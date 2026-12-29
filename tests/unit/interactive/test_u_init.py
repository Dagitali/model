"""
:mod:`tests.unit.interactive.test_u_init` module.

Check public imports for the interactive tools.
"""

from typing import Self

import modellang_core
from modellang_core.interactive import construct, repl

# SECTION: TESTS


class TestInteractiveExports:
    """Keep public class identities stable across clients."""

    def test_exports(self: Self) -> None:
        """Expose the same classes used by the shell and workbench."""
        assert modellang_core.ProofSession is construct.ProofSession
        assert modellang_core.Repl is repl.Repl


# !SECTION
