"""
:mod:`tests.integration.interactive.test_i_repl_help` module.

Replay interactive help topics as shell scripts.
"""

from typing import Self

import pytest

from modellang_core.interactive.repl_help import TOPICS
from tests import ROOT
from tests.support.cli import cli_output

# SECTION: TESTS


class TestReplHelp:
    """Keep every help example executable in a fresh workspace."""

    @pytest.mark.parametrize('topic', TOPICS)
    def test_help_examples(
        self: Self,
        topic: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Replay each help example verbatim in a fresh shell.

        Parameters
        ----------
        topic : str
            Name of the example requested at the prompt.
        monkeypatch : pytest.MonkeyPatch
            Resolve example paths from the repository root.
        """
        monkeypatch.chdir(ROOT)
        script = cli_output('repl', source=f':help {topic}\n')
        assert cli_output('repl', source=script).strip()


# !SECTION
