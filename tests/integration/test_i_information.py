"""
:mod:`tests.integration.test_i_information` module.

Test information measures on finite distributions.

Notes
-----
Compare independent and identical events and reject invalid tables.
"""

from fractions import Fraction as F
from math import log2
from pathlib import Path
from typing import Self

import pytest

from modellang_core import parse, v1
from modellang_core.information import entropy
from modellang_core.probability import Engine, engine
from tests.support.cli import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/probability/information.model'
SRC = FILE.read_text()
BASE = SRC.split('evaluate:')[0]


# !SECTION


# SECTION: FIXTURES


def load(
    src: str,
    name: str = 'Signal',
) -> Engine:
    """
    Select the probability engine for an information example.

    Parameters
    ----------
    src : str
        Source text to interpret.
    name : str, optional
        Identifier to look up or declare.

    Returns
    -------
    Engine
        Calculator for the selected distribution.
    """
    facts = parse(src)[1]
    assert hasattr(facts, 'schema')
    return engine(facts.schema, name)


# !SECTION


# SECTION: TESTS


class TestInformation:
    """Exercise information measures on finite distributions."""

    def test_channel(self: Self) -> None:
        """Measure information through a channel."""
        data = load(SRC).data
        assert isinstance(data['evaluations'], dict)
        assert isinstance(data['proofs'], list)
        assert isinstance(data['variables'], dict)
        assert [v['value'] for v in data['evaluations'].values()] == [
            '1',
            '3/2',
            '2',
            '1/2',
            '1/2',
            '1/2',
        ]
        assert [x['status'] for x in data['proofs']] == ['PROVED'] * 10
        assert v1.check(source=SRC)['valid']
        assert data['variables']['Y'] == {'0': '1/4', '1': '1/4', '2': '1/2'}

    def test_uniform(self: Self) -> None:
        """Calculate entropy for a uniform distribution."""
        for n in range(1, 33):
            assert float(entropy([F(1, n)] * n)) == pytest.approx(log2(n), abs=5e-8)
        assert entropy([F(0), F(1)]) == (0)

    def test_independent(self: Self) -> None:
        """Check independence using mutual information."""
        e = load(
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
        e = load(BASE)
        assert e.value('conditional_entropy(Y given Y)') == 0
        assert e.value('information_gain(Y given Y)') == F(3, 2)
        assert e.result('entropy(Y) = 1', True)['status'] == 'REFUTED'

    def test_worlds(self: Self) -> None:
        """Compute measures over weighted worlds."""
        e = load("""ontology: Signal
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
        e = load((FILE.parent / 'dice.model').read_text(), 'Dice')
        assert 'log' in str(e.value('entropy(Die)'))
        assert e.result('entropy(Die) > 5/2', True)['status'] == 'PROVED'
        assert e.result('entropy(Die) = 2.585', True)['status'] == 'REFUTED'

    @pytest.mark.parametrize(
        'a, b',
        [
            ('[4]', '[5]'),
            ('X,Y', 'X,X'),
            ('1, 1,', '0, 0,'),
            ('1/4', '1/3'),
            ('1/4', '-1/4'),
            ('0, 2,', '2,'),
        ],
    )
    def test_invalid_tables(
        self: Self,
        a: str,
        b: str,
    ) -> None:
        """
        Reject invalid probability tables.

        Parameters
        ----------
        a, b : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            parse(BASE.replace(a, b))

    def test_unrelated(self: Self) -> None:
        """Keep unrelated distributions separate."""
        with pytest.raises(ValueError, match='shared joint'):
            load(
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
        e = load(BASE)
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
            assert invoke('information', op, str(FILE), *args.split()) == (
                0,
                result + '\n',
                '',
            )
            assert 'usage:' in invoke('information', op, '--help')[1]
        assert (
            invoke('information', 'information-gain', str(FILE), 'X', 'given', 'Y')[0]
            == 2
        )
        assert invoke('prove', str(FILE))[1].count('PROVED goal') == 10

    def test_repl(self: Self) -> None:
        """Inspect information measures interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/information.repl').read_text(),
        )
        assert (code, err) == (0, '')
        assert 'gain = 1/2 bits' in out
        assert ':information entropy X' in out


# !SECTION
