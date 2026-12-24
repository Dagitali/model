"""
:mod:`tests.integration.test_i_information` module.

Test information measures on finite distributions.

Notes
-----
Compare independent and identical events and reject invalid tables.
"""

from fractions import Fraction as F
from math import log2
from typing import Self

import pytest

from modellang_core import parse, v1
from modellang_core.information import entropy
from tests import EXAMPLES
from tests.support.cli import cli_error, cli_output
from tests.support.examples import probability_engine
from tests.support.repl import run_script

# SECTION: CONSTANTS


FILE = EXAMPLES / 'probability/information.model'
SRC = FILE.read_text(encoding='utf-8')
BASE = SRC.split('evaluate:')[0]


# !SECTION


# SECTION: TESTS


class TestInformation:
    """Exercise information measures on finite distributions."""

    def test_channel(self: Self) -> None:
        """Measure information through a channel."""
        data = probability_engine(SRC).data
        assert isinstance(data['evaluations'], dict)
        assert isinstance(data['proofs'], list)
        assert isinstance(data['variables'], dict)
        values = [v['value'] for v in data['evaluations'].values()]
        assert values == ['1', '3/2', '2', '1/2', '1/2', '1/2']
        assert [x['status'] for x in data['proofs']] == ['PROVED'] * 10
        assert v1.check(source=SRC)['valid']
        assert data['variables']['Y'] == {'0': '1/4', '1': '1/4', '2': '1/2'}

    def test_uniform(self: Self) -> None:
        """Calculate entropy for a uniform distribution."""
        for n in range(1, 33):
            assert float(entropy([F(1, n)] * n)) == pytest.approx(log2(n), abs=5e-8)
        assert entropy([F(0), F(1)]) == 0

    def test_independent(self: Self) -> None:
        """Check independence using mutual information."""
        e = probability_engine(
            BASE.split('      0, 0')[0]
            + """      0, 0, 1/15
      0, 1, 4/15
      1, 0, 2/15
      1, 1, 8/15
""",
        )
        assert e.value('mutual_information(X,Y)') == 0
        assert e.value('conditional_entropy(X given Y)') == e.value('entropy(X)')

    def test_identity(self: Self) -> None:
        """Measure information shared with an identical variable."""
        e = probability_engine(BASE)
        assert e.value('conditional_entropy(Y given Y)') == 0
        assert e.value('information_gain(Y given Y)') == F(3, 2)
        assert e.result('entropy(Y) = 1', True)['status'] == 'REFUTED'

    def test_worlds(self: Self) -> None:
        """Compute measures over weighted worlds."""
        e = probability_engine("""ontology: Signal
version: 1
modal:
  valuation: complete
worlds:
  First:
    weight: 1/2
    facts: [A, B]
  Second:
    weight: 1/2
    facts: []
""")
        assert e.value('entropy(A)') == 1
        assert e.value('joint_entropy(A,B)') == 1
        assert e.value('conditional_entropy(A given B)') == 0
        assert e.value('mutual_information(A,B)') == 1
        assert e.value('entropy(A and not B)') == 0

    def test_irrational(self: Self) -> None:
        """Preserve symbolic logarithms."""
        e = probability_engine(FILE.with_name('dice.model').read_text(encoding='utf8'))
        assert 'log' in str(e.value('entropy(Die)'))
        assert e.result('entropy(Die) > 5/2', True)['status'] == 'PROVED'
        assert e.result('entropy(Die) = 2.585', True)['status'] == 'REFUTED'

    @pytest.mark.parametrize(
        ('original', 'replacement', 'reason'),
        [
            ('[4]', '[5]', 'expected distribution'),
            ('X,Y', 'X,X', 'distinct unused names'),
            ('1, 1,', '0, 0,', 'duplicate joint outcome'),
            ('1/4', '1/3', 'joint probabilities must sum'),
            ('1/4', '-1/4', 'probability outside'),
            ('0, 2,', '2,', 'expected two numeric outcomes'),
        ],
    )
    def test_invalid_tables(
        self: Self,
        original: str,
        replacement: str,
        reason: str,
    ) -> None:
        """
        Reject invalid probability tables.

        Parameters
        ----------
        original, replacement, reason : str
            Original text, its replacement and the expected diagnostic.
        """
        with pytest.raises(ValueError, match=reason):
            parse(BASE.replace(original, replacement))

    def test_unrelated(self: Self) -> None:
        """Keep unrelated distributions separate."""
        with pytest.raises(ValueError, match='shared joint'):
            probability_engine(
                BASE
                + """random_variables:
  Z:
    distribution[1]{value,probability}:
      0, 1
evaluate:
  bad: mutual_information(X,Z)
""",
            )

    def test_invalid_arguments(self: Self) -> None:
        """Reject invalid information requests."""
        e = probability_engine(BASE)
        for s in [
            'entropy(X,Y)',
            'entropy(Z)',
            'joint_entropy(X)',
            'conditional_entropy(X,Y)',
            'information_gain(X given )',
        ]:
            with pytest.raises(ValueError):
                e.result(s)

    def test_cli(self: Self) -> None:
        """Run information commands."""
        for op, args, result in [
            ('entropy', 'X', '1 bit'),
            ('joint-entropy', 'X and Y', '2 bits'),
            ('conditional-entropy', 'X given Y', '1/2 bits'),
            ('mutual-information', 'X and Y', '1/2 bits'),
            ('information-gain', 'X from Y', '1/2 bits'),
        ]:
            assert cli_output('information', op, FILE, *args.split()) == result + '\n'
        invalid = ('information', 'information-gain', FILE, 'X', 'given', 'Y')
        assert 'expected X from Y' in cli_error(*invalid)
        assert cli_output('prove', FILE).count('PROVED goal') == 10

    def test_repl(self: Self) -> None:
        """Inspect information measures interactively."""
        out = run_script('information', FILE)
        assert 'gain = 1/2 bits' in out
        assert ':information entropy X' in out


# !SECTION
