"""
:mod:`tests.integration.test_i_repl` module.

Test interactive commands and workspace edits.

Notes
-----
Verify cancellation, atomic updates and save and reload behavior.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.repl import Repl, command
from tests import EXAMPLES
from tests.support.cli import cli_error, invoke
from tests.support.repl import ReplSuite
from tests.support.workspace import FileSuite

# SECTION: TESTS


class TestRepl(ReplSuite, FileSuite):
    """Exercise interactive commands and workspace edits."""

    filename = 'my example.model'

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
        self.shell = Repl(EXAMPLES / 'shapes.model')
        answer = self.send(':select ?x where ?x is_a Square')
        assert 'rectangles' not in answer
        assert '(1 rows)' in answer
        result = self.send(':ask R is_a Square')
        assert 'UNKNOWN' in result
        assert 'PROVED' not in result

    def test_typed(self: Self) -> None:
        """Edit a typed ontology."""
        self.shell = Repl(EXAMPLES / 'analogy/ecology.model')
        assert 'PROVED' in self.send(':ask Oak is_a Organism')
        assert 'Ecology.Oak' in self.send(':select ?x where ?x is_a Tree')

    def test_atomic(self: Self) -> None:
        """Keep rejected edits atomic."""
        self.send('Tile is_a Square')
        src = self.shell.source
        with pytest.raises(ValueError, match='invalid atom'):
            self.send('nonsense')
        assert self.shell.source == src
        self.send(':begin', 'facts:', '  - Ada is_a Person', '  - broken')
        with pytest.raises(ValueError, match='invalid atom'):
            self.send(':end')
        assert self.shell.source == src
        with pytest.raises(FileNotFoundError):
            self.send(f':load {self.path}')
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
        source = 'ontology: Fresh\nversion: 1\nclasses:\n  - Circle'
        self.send(':replace', *source.splitlines(), ':end')
        assert 'VALID' in self.send(':check')
        assert 'Fresh' in self.shell.source

    def test_save_reload(self: Self) -> None:
        """Save and reload a workspace."""
        save, load = f':save {self.path}', f':load {self.path}'
        self.send('A is_a Square', save, load, 'B is_a Square')
        with pytest.raises(FileExistsError):
            self.send(save)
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
        self.shell = Repl(EXAMPLES / 'proofs/squares.model')
        assert 'VERIFIED' in self.send(':proof', 'next', 'next', ':back')
        assert self.shell.proof is None
        assert 'PROVED' in self.send(':prove')

    @pytest.mark.parametrize(
        ('source', 'status', 'message'),
        [
            (
                (EXAMPLES / 'repl/geometry.repl').read_text(encoding='utf-8'),
                0,
                'VERIFIED all',
            ),
            (':begin\nfacts:\n', 2, 'Unfinished block discarded'),
            ('bad\n:show\n', 2, 'Error:'),
        ],
        ids=['geometry', 'unfinished-block', 'invalid-input'],
    )
    def test_script(
        self: Self,
        source: str,
        status: int,
        message: str,
    ) -> None:
        """
        Replay an interactive script and check the appropriate stream.

        Parameters
        ----------
        source : str
            Script supplied on standard input.
        status : int
            Expected exit code.
        message : str
            Expected result or diagnostic.
        """
        code, output, error = invoke('repl', source=source)
        assert code == status
        assert message in (error if status else output)

    def test_interrupted_block(
        self: Self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Resume the interactive prompt after cancelling an unfinished block.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Capture the welcome message and any unexpected errors.
        """
        with (
            patch('sys.stdin.isatty', return_value=True),
            patch(
                'builtins.input',
                side_effect=[':begin', KeyboardInterrupt, ':quit'],
            ) as read,
        ):
            assert command([]) == 0
        assert [call.args[0] for call in read.call_args_list] == [
            'model> ',
            '... ',
            'model> ',
        ]
        output, error = capsys.readouterr()
        assert ':quit' in output
        assert not error

    def test_missing_workspace(self: Self) -> None:
        """Report a missing startup file before processing commands."""
        assert self.path.name in cli_error('repl', self.path)


# !SECTION
