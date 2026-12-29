"""
:mod:`tests.integration.test_i_repl` module.

Test interactive commands and workspace edits.

Notes
-----
Verify cancellation, atomic updates, and save and reload behavior.
"""

from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.cli import main
from modellang_core.repl import Repl
from modellang_core.repl_help import TOPICS
from modellang_core.syntax import parse, serialize
from tests import EXAMPLES, ROOT
from tests.support.cli import cli_error, cli_output
from tests.support.learning import BRIDGE, FACT, SQUARES
from tests.support.repl import ReplSuite
from tests.support.workspace import FileSuite

# SECTION: TESTS


class TestRepl(ReplSuite, FileSuite):
    """Exercise interactive commands and workspace edits."""

    filename = 'my example.model'

    def test_assumption_numbering(self: Self) -> None:
        """Preserve assumption numbering across retraction and reload."""
        self.send(*BRIDGE, ':learn', ':approve 1', ':retract 1')
        self.send(f':save {self.path}', f':load {self.path}')
        self.send('Is every square a rhombus?', ':learn', ':approve 1')
        assert 'ASSUMPTION 2' in self.send(':assumptions')

    def test_atomic(self: Self) -> None:
        """Keep rejected edits atomic."""
        self.send('Tile is_a Square')
        src = self.shell.source
        self.assert_rejected('nonsense', 'invalid atom')
        self.send(':begin', 'facts:', '  - Ada is_a Person', '  - broken')
        self.assert_rejected(':end', 'invalid atom')
        with pytest.raises(FileNotFoundError):
            self.send(f':load {self.path}')
        assert self.shell.source == src
        self.send(':undo')
        assert 'Tile' not in self.shell.source

    def test_command_whitespace(self: Self) -> None:
        """Accept tabs before arguments and preserve spaces in file names."""
        self.send(':fact\tTile is_a Square', f':save\t{self.path}', ':new')
        self.send(f':load\t{self.path}')
        assert 'PROVED' in self.send(':ask\tTile is_a Square')
        self.send(':alias\tfigure = Square', ':alias\tfigure = Rectangle')
        assert ':choose' in self.send('Tile is a figure.')
        assert 'Accepted' in self.send(':choose\t2')

    def test_existing_commands(self: Self) -> None:
        """Preserve existing command behavior."""
        self.shell = Repl(EXAMPLES / 'shapes.model')
        answer = self.send(':select ?x where ?x is_a Square')
        assert 'rectangles' not in answer
        assert '(1 rows)' in answer
        result = self.send(':ask R is_a Square')
        assert 'UNKNOWN' in result
        assert 'PROVED' not in result

    def test_grammatical_predicates(self: Self) -> None:
        """Explain adjective rules and preserve the direction of verbs."""
        self.send('Jerry is a mouse.')
        assert 'UNKNOWN' in self.send('Is Jerry small?')
        self.send('All mice are small.')
        result = self.send('Is Jerry small?', 'Why?')
        assert 'PROVED' in result
        assert 'Every mouse is small.' in result
        assert 'Therefore Jerry is small.' in result
        assert 'a small' not in result
        assert 'UNKNOWN' in self.send('Is every small thing a mouse?')
        self.send('No mouse is large.')
        assert 'Therefore Jerry is not large.' in self.send('Is Jerry large?', 'Why?')
        self.send('Tom chases Jerry.')
        assert 'Therefore Tom chases Jerry.' in self.send(
            'Does Tom chase Jerry?',
            'Why?',
        )
        assert 'UNKNOWN' in self.send('Does Jerry chase Tom?')
        self.send('Tom does not teach Jerry.')
        result = self.send('Does Tom teach Jerry?', 'Why?')
        assert 'DISPROVED' in result
        assert 'Therefore Tom does not teach Jerry.' in result

    def test_graph(self: Self) -> None:
        """Display the current graph."""
        out = self.path.with_suffix('.html')
        graph = f':graph {out}'
        self.send('Tile is_a Square', graph)
        assert 'Tile' in out.read_text(encoding='utf-8')
        with pytest.raises(FileExistsError):
            self.send(graph)

    @pytest.mark.parametrize(
        ('line', 'reason'),
        [
            ('Every does not have has 4 sides.', 'Expected a property and value'),
            (':alias malformed', 'use :alias'),
            (':learn', 'UNKNOWN answer first'),
            (':reload', 'no loaded file'),
            (':select missing', 'use :select'),
        ],
    )
    def test_invalid_command(
        self: Self,
        line: str,
        reason: str,
    ) -> None:
        """
        Keep a scratch workspace intact after an invalid command.

        Parameters
        ----------
        line, reason : str
            Command and the expected diagnostic.
        """
        self.assert_rejected(line, reason)

    def test_missing_workspace(self: Self) -> None:
        """Report a missing startup file before processing commands."""
        assert self.path.name in cli_error('repl', self.path)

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

    def test_negative_round_trip(self: Self) -> None:
        """Round-trip negative statements through an isolated ontology."""
        self.send(
            'No square is a circle.',
            'Tile is a square.',
            'Tile does not have 3 sides.',
        )
        self.send(f':save {self.path}', ':new', f':load {self.path}')
        assert 'DISPROVED' in self.send('Is Tile a circle?')
        restored = serialize(parse(self.shell.source))
        assert '¬?x is_a Circle' in restored
        assert '¬Tile has_a sides 3' in restored

    @pytest.mark.parametrize('leave', [':back', 'quit'])
    def test_proof(
        self: Self,
        leave: str,
    ) -> None:
        """
        Leave proof mode without closing the workspace.

        Parameters
        ----------
        leave : str
            Command that returns to the ontology prompt.
        """
        self.shell = Repl(EXAMPLES / 'proofs/squares.model')
        assert 'apply RULE' in self.send(':proof', ':help\tapply')
        assert 'VERIFIED' in self.send('apply\t1', ':help', 'next', leave)
        assert self.shell.proof is None
        assert 'PROVED' in self.send(':prove')

    def test_question(self: Self) -> None:
        """Answer a question in the current workspace."""
        self.send('Tile is_a Square', ':rule sub: ?x is_a Square ⇒ ?x is_a Rectangle')
        src = self.shell.source
        assert 'PROVED' in self.send(':ask Tile is_a Rectangle')
        assert 'UNKNOWN' in self.send(':ask Tile is_a Circle')
        assert 'Tile' in self.send(':select ?x where ?x is_a Rectangle')
        assert self.shell.source == src

    def test_replace_cancel(self: Self) -> None:
        """Cancel a pending replacement."""
        old = self.shell.source
        self.send(':replace', 'bad', ':cancel')
        assert self.shell.source == old
        source = 'ontology: Fresh\nversion: 1\nclasses:\n  - Circle'
        assert 'UNKNOWN' in self.send('Tile is_a Square', ':ask Tile is_a Circle')
        report = self.send(':replace', *source.splitlines(), ':end')
        assert 'UNKNOWN → UNAVAILABLE · Question · Tile is_a Circle' in report
        assert 'VALID' in self.send(':check')
        assert 'Fresh' in self.shell.source

    def test_save_conversation(self: Self) -> None:
        """Save the conversation without persisting transient questions."""
        question = 'Is Tile a quadrilateral?'
        self.send(*SQUARES, question, f':save {self.path}')
        assert 'proofs:' not in self.path.read_text(encoding='utf-8')
        self.shell = Repl(self.path)
        assert 'PROVED' in self.send(question)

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

    def test_typed(self: Self) -> None:
        """Edit a typed ontology."""
        self.shell = Repl(EXAMPLES / 'analogy/ecology.model')
        assert 'PROVED' in self.send(':ask Oak is_a Organism')
        assert 'Ecology.Oak' in self.send(':select ?x where ?x is_a Tree')

    @pytest.mark.parametrize(
        ('turns', 'context'),
        [(BRIDGE, ('Tile is a square.',)), (FACT, ())],
        ids=['bridge', 'fact'],
    )
    def test_reopen_assumptions(
        self: Self,
        turns: tuple[str, ...],
        context: tuple[str, ...],
    ) -> None:
        """
        Reopen a workspace containing approved assumptions.

        Parameters
        ----------
        turns : tuple of str
            Conversation leading to the proposed assumption.
        context : tuple of str
            Additional premises needed after reopening.
        """
        self.send(*turns, ':learn', ':approve 1', f':save {self.path}')
        self.shell = Repl(self.path)
        assert 'ASSUMPTION 1' in self.send(':assumptions')
        assert '[ASSUMPTION 1]' in self.send(*context, 'Is Tile a rhombus?')


class TestReplCommand:
    """Exercise scripted and interactive input without a second REPL."""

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
        inputs = [':begin', KeyboardInterrupt, ':quit']
        with (
            patch.dict('sys.modules', readline=None),
            patch('sys.stdin.isatty', return_value=True),
            patch('builtins.input', side_effect=inputs) as read,
        ):
            assert main(['repl']) == 0
        prompts = [call.args[0] for call in read.call_args_list]
        assert prompts == ['model> ', '... ', 'model> ']
        output, error = capsys.readouterr()
        assert ':quit' in output
        assert not error

    def test_invalid_input(self: Self) -> None:
        """Preserve a script error even when a valid command follows."""
        assert 'Error:' in cli_error('repl', source='bad\n:show\n')
        assert 'unknown command' in cli_error('repl', source='\n# comment\n:typo\n')

    def test_script(self: Self) -> None:
        """Replay a geometry script and require a clean transcript."""
        script = (EXAMPLES / 'repl/geometry.repl').read_text(encoding='utf-8')
        assert 'VERIFIED all' in cli_output('repl', source=script)

    def test_unfinished_block(self: Self) -> None:
        """Report incomplete input on stderr at the end of a script."""
        assert 'Unfinished block discarded' in cli_error(
            'repl',
            source=':begin\nfacts:\n',
        )


# !SECTION
