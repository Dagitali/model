"""
:mod:`tests.support.repl` module.

Isolate interactive workspaces and capture consecutive REPL turns.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Repl
from tests.support.cli import invoke

# SECTION: FUNCTIONS


def run_script(
    name: str,
    ontology: Path | None = None,
) -> str:
    """
    Replay a bundled session and require a clean exit without diagnostics.

    Parameters
    ----------
    name : str
        Script name without the .repl extension.
    ontology : Path, optional
        Initial workspace. Omit it to exercise the bare CLI entry point.

    Returns
    -------
    str
        Complete transcript for domain-specific assertions.
    """
    script = Path(__file__).resolve().parents[2] / 'examples/repl' / f'{name}.repl'
    args = ('repl', ontology) if ontology is not None else ()
    status, output, error = invoke(*args, source=script.read_text(encoding='utf-8'))
    assert (status, error) == (0, ''), (script, error)
    return output


# !SECTION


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
