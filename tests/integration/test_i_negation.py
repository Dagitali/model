"""
:mod:`tests.integration.test_i_negation` module.

Test explicit negation under open-world reasoning.

Notes
-----
Check contradictions separately from facts with missing evidence.
"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Self

import pytest

from modellang_core import Repl
from modellang_core.certificates import certificate, checked
from modellang_core.exchange import build
from modellang_core.kernel import replay
from modellang_core.presentation import lean
from modellang_core.syntax import atom, parse, serialize
from tests.support.cli import invoke

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[2] / 'examples'
SOURCE = (D / 'negation.model').read_text()


# !SECTION


# SECTION: TESTS


class TestNegation:
    """Exercise explicit negation under open-world reasoning."""

    @pytest.fixture(autouse=True)
    def prepare_workspace(self: Self) -> None:
        """Create a fresh interactive session for signed facts."""
        self.shell = Repl()

    def send(
        self: Self,
        *lines: str,
    ) -> str:
        """
        Collect responses to the supplied statements and queries.

        Parameters
        ----------
        *lines : str
            Lines in their original order.

        Returns
        -------
        str
            Captured interactive responses.
        """
        with redirect_stdout(StringIO()) as out:
            for line in lines:
                self.shell.feed(line)
        return out.getvalue()

    def test_open_world(self: Self) -> None:
        """Distinguish absence from explicit negation."""
        for q in ('Is Tile a circle?', 'Is Tile not a circle?'):
            assert 'UNKNOWN' in self.send(q)

    def test_both_directions(self: Self) -> None:
        """Check both signs of a literal."""
        self.send('Tile is not a circle.')
        assert self.send('Is it a circle?').startswith('DISPROVED')
        assert 'Tile is not a circle' in self.send('Why?')
        assert self.send('Is it not a circle?').startswith('PROVED')
        self.send('Tile is a square.')
        assert self.send('Is Tile not a square?').startswith('DISPROVED')

    def test_property(self: Self) -> None:
        """Negate a property assertion."""
        self.send('Tile does not have three sides.')
        assert 'DISPROVED' in self.send('Does it have 3 sides?')
        assert self.send('Does it not have 3 sides?').startswith('PROVED')
        assert 'UNKNOWN' in self.send('Does it have 4 sides?')

    def test_alias(self: Self) -> None:
        """Parse equivalent negation spellings."""
        assert atom('not Tile is_a Square') == atom('¬Tile is_a Square')
        with pytest.raises(ValueError):
            atom('¬¬Tile is_a Square')

    def test_rule_contradiction(self: Self) -> None:
        """Detect a rule-derived contradiction."""
        self.send('No square is a circle.', 'Tile is a circle.')
        old = self.shell.source
        with pytest.raises(ValueError, match='CONTRADICTION'):
            self.send('Tile is a square.')
        assert old == self.shell.source
        assert 'CONTRADICTION' in self.send(':conflicts')

    def test_missing_is_not_negative(self: Self) -> None:
        """Keep missing evidence distinct from negative evidence."""
        self.send(':rule deny: ¬?x is_a Circle ⇒ ?x is_a Excluded', 'Tile is a square.')
        assert 'UNKNOWN' in self.send('Is Tile an excluded?')
        assert 'UNKNOWN → PROVED' in self.send('Tile is not a circle.')

    def test_counterexample(self: Self) -> None:
        """Produce a counterexample to a signed claim."""
        self.send('No square is a circle.')
        assert 'UNKNOWN' in self.send('Is every square a circle?')
        self.send('Tile is a square.')
        assert 'DISPROVED' in self.send('Is every square a circle?')
        out = self.send('Why?')
        assert 'Tile is a square' in out
        assert 'Tile is not a circle' in out

    def test_typed(self: Self) -> None:
        """Check signed claims against the schema."""
        self.shell = Repl(D / 'concepts/geometry.model')
        assert 'DISPROVED' in self.send('Is ABCD a triangle?')
        assert self.send('Is ABCD not a triangle?').startswith('PROVED')
        assert 'DISPROVED' in self.send('Does ABCD not have four sides?')

    def test_learn_retract(self: Self) -> None:
        """Learn and retract signed premises."""
        self.send(
            'No square is a circle.',
            'Is Tile not a circle?',
            ':propose Tile is_a Square',
            ':approve 1',
            'Is Tile a circle?',
        )
        assert 'DISPROVED → UNKNOWN' in self.send(':impact 1')
        assert 'DISPROVED → UNKNOWN' in self.send(':retract 1')
        assert 'UNKNOWN → DISPROVED' in self.send(':undo')

    def test_roundtrip(self: Self) -> None:
        """Round-trip negative statements."""
        self.send(
            'No square is a circle.',
            'Tile is a square.',
            'Tile does not have 3 sides.',
        )
        with TemporaryDirectory() as d:
            path = Path(d) / 'copy.model'
            self.send(f':save {path}', ':new', f':load {path}')
            assert 'DISPROVED' in self.send('Is Tile a circle?')
        assert '¬?x is_a Circle' in serialize(parse(self.shell.source))
        assert '¬Tile has_a sides 3' in serialize(parse(self.shell.source))

    def test_certificate(self: Self) -> None:
        """Replay a proof with negative literals."""
        payload = replay(certificate(checked(SOURCE, None)))
        assert '¬' in lean(payload)
        assert payload['claims'][0]['goal'][0] == '¬isa'

    def test_cli(self: Self) -> None:
        """Run signed queries through the CLI."""
        code, out, err = invoke('run', '-', source=SOURCE)
        assert (code, err) == (0, '')
        assert 'Tile\n(1 rows)' in out
        code, out, err = invoke(
            'prove',
            '-',
            source=SOURCE.replace('- ¬Tile is_a Circle', '- Tile is_a Circle'),
        )
        assert code == 1
        assert 'DISPROVED Tile' in out

    def test_typed_property(self: Self) -> None:
        """Type-check a negative property claim."""
        self.shell = Repl(D / 'concepts/geometry.model')
        self.send('ABCD does not have 3 sides.')
        assert 'ABCD' in self.send(':select ?x where ¬?x has_a sides 3')
        with pytest.raises(ValueError, match='RDF'):
            build(self.shell.source)

    def test_help(self: Self) -> None:
        """Show negation help."""
        assert 'DISPROVED' in self.send(':help negation')

    def test_script(self: Self) -> None:
        """Replay the signed reasoning script."""
        code, out, err = invoke(source=(D / 'repl/negation.repl').read_text())
        assert (code, err) == (0, '')
        assert 'UNKNOWN → DISPROVED' in out

    def test_sciences(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Check negative facts in science examples.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for area in 'si physics chemistry biology geology meteorology astronomy computer_science'.split():
            with subtests.test(area=area):
                code, out, err = invoke(
                    'prove',
                    str(D / 'sciences' / (area + '.model')),
                )
                assert (code, err) == (0, ''), out
                assert 'PROVED goal' in out


# !SECTION
