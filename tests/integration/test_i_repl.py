"""
:mod:`tests.integration.test_i_repl` module.

Test interactive commands and workspace edits.

Notes
-----
Verify cancellation, atomic updates and save and reload behavior.
"""

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.repl import Repl, command

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'


# !SECTION


# SECTION: TESTS


class TestRepl:
    """Exercise interactive commands and workspace edits."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Prepare a fresh interactive workspace.

        Parameters
        ----------
        tmp_path : Path
            Isolated workspace for this test.
        """
        self.path = tmp_path / 'my example.model'
        self.shell = Repl()

    def send(
        self: Self,
        *lines: str,
    ) -> str:
        """
        Collect the transcript for the requested commands.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured interactive responses.
        """
        with redirect_stdout(io.StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_question(self: Self) -> None:
        """Answer a question in the current workspace."""
        self.send('Tile is_a Square', ':rule sub: ?x is_a Square ⇒ ?x is_a Rectangle')
        src = self.shell.source
        assert 'PROVED' in self.send(':ask Tile is_a Rectangle')
        assert 'UNKNOWN' in self.send(':ask Tile is_a Circle')
        assert 'Tile' in self.send(':select ?x where ?x is_a Rectangle')
        assert self.shell.source == src

    def test_existing_commands(self: Self) -> None:
        """Preserve existing command behavior."""
        self.shell = Repl(D / 'shapes.model')
        answer = self.send(':select ?x where ?x is_a Square')
        assert 'rectangles' not in answer
        assert '(1 rows)' in answer
        result = self.send(':ask R is_a Square')
        assert 'UNKNOWN' in result
        assert 'PROVED' not in result

    def test_typed(self: Self) -> None:
        """Edit a typed ontology."""
        self.shell = Repl(D / 'analogy/ecology.model')
        assert 'PROVED' in self.send(':ask Oak is_a Organism')
        assert 'Ecology.Oak' in self.send(':select ?x where ?x is_a Tree')

    def test_atomic(self: Self) -> None:
        """Keep rejected edits atomic."""
        self.send('Tile is_a Square')
        src = self.shell.source
        for case in [
            ['nonsense'],
            [':begin', 'facts:', '  - Ada is_a Person', '  - broken', ':end'],
            [':load missing-file-12345.model'],
        ]:
            with pytest.raises((ValueError, OSError)):
                self.send(*case)
            assert self.shell.source == src
        self.send(':undo')
        assert 'Tile' not in self.shell.source

    def test_multiline(self: Self) -> None:
        """Accept multiline declarations."""
        self.send(
            'A is_a Square',
            ':begin',
            'facts:',
            '  - B is_a Square',
            'is_a:',
            '  Square: Rectangle',
            ':end',
        )
        assert self.shell.source.count('facts:') == 1
        assert '(2 rows)' in self.send(':select ?x where ?x is_a Rectangle')
        self.send(':undo')
        assert 'Rectangle' not in self.shell.source

    def test_replace_cancel(self: Self) -> None:
        """Cancel a pending replacement."""
        old = self.shell.source
        self.send(':replace', 'bad', ':cancel')
        assert self.shell.source == old
        self.send(
            ':replace',
            'ontology: Fresh',
            'version: 1',
            'classes:',
            '  - Circle',
            ':end',
        )
        assert 'VALID' in self.send(':check')
        assert 'Fresh' in self.shell.source

    def test_save_reload(self: Self) -> None:
        """Save and reload a workspace."""
        self.send(
            'A is_a Square',
            ':save ' + str(self.path),
            ':load ' + str(self.path),
            'B is_a Square',
        )
        with pytest.raises(FileExistsError):
            self.send(':save ' + str(self.path))
        self.send(':reload')
        assert 'B is_a' not in self.shell.source
        self.send(':undo')
        assert 'B is_a' in self.shell.source

    def test_graph(self: Self) -> None:
        """Display the current graph."""
        out = self.path.with_suffix('.html')
        self.send('Tile is_a Square', ':graph ' + str(out))
        assert 'Tile' in out.read_text()
        with pytest.raises(FileExistsError):
            self.send(':graph ' + str(out))

    def test_proof(self: Self) -> None:
        """Inspect proof evidence."""
        self.shell = Repl(D / 'proofs/squares.model')
        assert 'VERIFIED' in self.send(':proof', 'next', 'next', ':back')
        assert self.shell.proof is None
        assert 'PROVED' in self.send(':prove')

    def test_script(self: Self) -> None:
        """Replay an interactive script."""
        for source, expected in [
            ((D / 'repl/geometry.repl').read_text(), 0),
            (':begin\nfacts:\n', 2),
            ('bad\n:show\n', 2),
        ]:
            with (
                patch('sys.stdin', io.StringIO(source)),
                redirect_stdout(io.StringIO()) as out,
                redirect_stderr(io.StringIO()),
            ):
                assert command([]) == expected
                if expected == 0:
                    assert 'VERIFIED all' in out.getvalue()


# !SECTION
