"""
:mod:`tests.integration.test_i_fuzzy` module.

Test exact membership functions and fuzzy set operations.

Notes
-----
Check threshold boundaries, operator precedence and separate domains.
"""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, ClassVar, Self

import pytest

from modellang_core import parse, v1
from modellang_core.fuzzy import cut, degree, membership, result
from tests.support.cli import invoke
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/math/fuzzy.model'
SRC = FILE.read_text(encoding='utf8')
BASE = SRC.split('modal:')[0]


# !SECTION


# SECTION: TESTS


class TestFuzzy:
    """Exercise exact membership functions and fuzzy set operations."""

    schema: ClassVar[dict[str, Any]]
    data: ClassVar[dict[str, Any]]
    sets: ClassVar[dict[str, Any]]

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """
        Load the shared fuzzy membership example.
        """
        cls.schema = parse(SRC)[1].schema
        cls.data = cls.schema['fuzzy']['Comfort']
        cls.sets = cls.data['sets']

    def test_numeric_shapes(self: Self) -> None:
        """Evaluate numeric membership shapes."""
        for name, points in {
            'Warm': {5: 0, 10: 0, 15: F(1, 2), 20: 1, 24: F(3, 5), 30: 0, 31: 0},
            'Comfortable': {
                14: 0,
                15: 0,
                16: F(1, 4),
                19: 1,
                20: 1,
                23: 1,
                24: F(3, 4),
                27: 0,
                30: 0,
            },
            'Hot': {10: 0, 20: 0, 25: F(1, 2), 30: 1, 35: 1},
            'Cool': {-5: 1, 10: 1, 13: F(7, 10), 20: 0, 30: 0},
        }.items():
            for x, expected in points.items():
                assert membership(self.sets[name], str(x)) == expected

    def test_fractional(self: Self) -> None:
        """Preserve fractional grades."""
        spec = parse(BASE.replace('10, 20, 30', '-1/2, 0, 1.5'))[1].schema['fuzzy'][
            'Comfort'
        ]['sets']['Warm']
        assert membership(spec, '-1/4') == F(1, 2)
        assert membership(spec, '1/2') == F(2, 3)

    def test_boundaries(self: Self) -> None:
        """Include exact cut boundaries."""
        for shape, expected in {
            'Warm': '[15, 25]',
            'Hot': '[25, ∞)',
            'Cool': '(-∞, 15]',
            'Comfortable': '[17, 25]',
            'Quiet': '[Cafe, Library]',
        }.items():
            assert cut(self.sets[shape], F(1, 2)) == expected
        assert cut(self.sets['Warm'], F(1)) == '[20, 20]'
        assert cut(self.sets['Comfortable'], F(1)) == '[19, 23]'
        assert cut(self.sets['Warm'], F(0)) == '(-∞, ∞)'
        assert cut(self.sets['Quiet'], F(1)) == '[]'

    def test_de_morgan(self: Self) -> None:
        """Check De Morgan identities."""
        for i, j in product(range(11), repeat=2):
            sets = {
                k: {'shape': 'table', 'members': {'x': str(F(v, 10))}}
                for k, v in (('A', i), ('B', j))
            }
            for expr, expected in [
                ('A and B', min(i, j)),
                ('A or B', max(i, j)),
                ('not (A and B)', 10 - min(i, j)),
                ('¬A ∨ ¬B', 10 - min(i, j)),
                ('¬(A ∨ B)', 10 - max(i, j)),
                ('not A and not B', 10 - max(i, j)),
            ]:
                assert degree(sets, expr, 'x', []) == F(expected, 10)

    def test_precedence(self: Self) -> None:
        """Check fuzzy operator precedence."""
        assert degree(self.sets, 'Warm or Hot and Cool', '24', []) == F(3, 5)
        assert degree(self.sets, '(Warm or Hot) and Cool', '24', []) == 0
        assert degree(self.sets, 'not not Warm', '24', []) == F(3, 5)

    def test_table(self: Self) -> None:
        """Read tabular membership data."""
        assert degree(self.sets, 'Quiet', 'Library', []) == F(9, 10)
        with pytest.raises(ValueError, match='unlisted'):
            degree(self.sets, 'Quiet', 'Office', [])

    def test_separate_engines(self: Self) -> None:
        """Keep membership and probability engines separate."""
        assert self.data['evaluations']['warmth']['value'] == '3/5'
        prob = self.schema['probability']['Comfort']
        assert prob['evaluations']['forecast']['value'] == '1/4'
        assert len(prob['proofs']) == 1
        assert len(self.data['proofs']) == 9
        for claim in [
            'degree(Warm, 24) = probability(Warm)',
            'probability(Warm) = degree(Warm, 24)',
        ]:
            with pytest.raises(ValueError, match='separate expressions'):
                parse(SRC + '  - ' + claim + '\n')
        with pytest.raises(ValueError, match='separate expressions'):
            parse(
                SRC.replace(
                    'forecast: probability(Warm)',
                    'forecast: probability(Warm) + degree(Warm, 24)',
                ),
            )

    @pytest.mark.parametrize(
        'old, new',
        [
            ('version: 1', compatibility_header(26)),
            ('9/10', '1.1'),
            ('9/10', '-1/10'),
            ('9/10', '1/0'),
            ('triangle', 'bell'),
            ('10, 20, 30', '10, 10, 20'),
            ('10, 20, 30', '10, 30'),
            ('20, 30', '20, 10'),
            ('Quiet:', 'and:'),
            ('Cafe:', 'Library:'),
        ],
    )
    def test_invalid_declarations(
        self: Self,
        old: str,
        new: str,
    ) -> None:
        """
        Reject malformed set declarations.

        Parameters
        ----------
        old, new : str
            Original text and its replacement.
        """
        with pytest.raises(ValueError):
            parse(BASE.replace(old, new))

    @pytest.mark.parametrize(
        'text',
        [
            'degree(Unknown, 20)',
            'degree(Warm and, 21)',
            'degree((Warm, 10)',
            'degree(Warm or Quiet, 19)',
            'degree(Warm Hot, 20)',
            'degree(Hot, xyz)',
            'degree(Hot, 1/0)',
        ],
    )
    def test_invalid_expressions(
        self: Self,
        text: str,
    ) -> None:
        """
        Reject invalid membership expressions.

        Parameters
        ----------
        text : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            result(self.sets, text)

    def test_refutation(self: Self) -> None:
        """Refute a false membership assertion."""
        with TemporaryDirectory() as d:
            p = Path(d) / 'refuted.model'
            p.write_text(BASE + 'prove:\n  - degree(Warm, 24) = 1\n', encoding='utf8')
            status, out, _ = invoke('prove', str(p))
            assert status == 1
            assert 'REFUTED goal' in out
            assert '"left": "3/5"' in out

    def test_standalone(self: Self) -> None:
        """Check standalone membership operations."""
        src = BASE + 'prove:\n  - 3/5 =\n      degree(Warm, 24)\n'
        schema = parse(src)[1].schema
        assert schema['fuzzy']['Comfort']['proofs'][0]['status'] == 'PROVED'
        assert 'probability' not in schema
        assert v1.check(source=src)['valid']

    def test_cli(self: Self) -> None:
        """Run fuzzy set commands."""
        for op, args, expected in [
            ('degree', ['Warm', 'and', 'not', 'Hot', 'at', '24'], '3/5'),
            ('degree', ['Cool', 'at', '-1/2'], '1'),
            ('degree', ['Warm and Hot', 'at', '24'], '2/5'),
            ('cut', ['Warm', 'at', '0.5'], '[15, 25]'),
        ]:
            assert invoke('fuzzy', op, str(FILE), *args) == (0, expected + '\n', '')
        assert 'triangle' in invoke('fuzzy', 'report', str(FILE))[1]
        for bad in ['-0.1', '1.01', '3/0']:
            assert invoke('fuzzy', 'cut', str(FILE), 'Warm', 'at', bad)[0] == 2
        assert invoke('prove', str(FILE))[1].count('PROVED goal') == 10

    def test_help(self: Self) -> None:
        """Show fuzzy set help."""
        for op in ['report', 'degree', 'cut']:
            assert 'usage: model fuzzy ' + op in invoke('fuzzy', op, '--help')[1]

    def test_repl(self: Self) -> None:
        """Inspect membership interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/fuzzy.repl').read_text(),
        )
        assert (code, err) == (0, '')
        assert '3/5\n2/5\n3/5\n[15, 25]\n[Cafe, Library]' in out


# !SECTION
