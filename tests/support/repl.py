"""
:mod:`tests.support.repl` module.

Isolate interactive workspaces and capture consecutive REPL turns.
"""

from contextlib import redirect_stdout
from io import StringIO
from typing import Self

import pytest

from modellang_core import Repl

# SECTION: CLASSES


class ReplSuite:
    """Share session setup across interactive command suites."""

    shell: Repl

    @pytest.fixture(autouse=True)
    def start_session(self: Self) -> None:
        """Start each conversation with fresh facts and revision history."""
        self.shell = Repl()

    def send(
        self: Self,
        *lines: str,
    ) -> str:
        """
        Feed statements, queries and commands to the current workspace.

        Parameters
        ----------
        *lines : str
            Consecutive turns in their original order.

        Returns
        -------
        str
            Interactive transcript for these turns alone, including
            responses to learning commands and premise retractions.
        """
        with redirect_stdout(StringIO()) as output:
            for line in lines:
                self.shell.feed(line)
        return output.getvalue()


# !SECTION
