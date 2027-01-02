"""
:mod:`tests.integration.logic.test_i_fuzzy` module.

Test exact membership functions and fuzzy set operations.

Notes
-----
Check threshold boundaries, operator precedence, and separate domains.
"""

from collections.abc import Callable
from fractions import Fraction as F
from itertools import product
from typing import Any, ClassVar, Self

import pytest

from modellang_core import parse, v1
from modellang_core.logic import fuzzy
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import cli_error, cli_output
from tests.support.examples import InvalidParseSuite
from tests.support.headers import compatibility_header
from tests.support.repl import run_script

# SECTION: TYPE ALIASES


type Spec = dict[str, Any]


# !SECTION


# SECTION: CONSTANTS


membership: Callable[[Spec, str], F] = fuzzy.membership
cut: Callable[[Spec, F], str] = fuzzy.cut
degree: Callable[[dict[str, Spec], str, str, list[object]], F] = fuzzy.degree


FILE = EXAMPLES / 'math/fuzzy.model'
SRC = FILE.read_text(encoding='utf8')
BASE = SRC.partition('modal:')[0]
EVALUATION = BASE + 'evaluate:\n  invalid: '


# !SECTION


# SECTION: TESTS


class TestFuzzy:
    """Exercise exact membership functions and fuzzy set operations."""

    schema: ClassVar[dict[str, Any]]
    data: ClassVar[dict[str, Any]]
    sets: ClassVar[dict[str, Spec]]

    # SECTION: FIXTURES

    @pytest.fixture(scope='class', autouse=True)
    @classmethod
    def prepare_examples(cls: type[Self]) -> None:
        """Load the shared fuzzy membership example."""
        facts = parse(SRC)[1]
        assert hasattr(facts, 'schema')
        cls.schema = facts.schema
        cls.data = cls.schema['fuzzy']['Comfort']
        cls.sets = cls.data['sets']

    # !SECTION

    # SECTION: TESTS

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
        assert cut(self.sets['Warm'], F(1, 3)) == '[40/3, 80/3]'
        for endpoint in ('40/3', '80/3'):
            assert membership(self.sets['Warm'], endpoint) == F(1, 3)
        assert cut(self.sets['Comfortable'], F(1)) == '[19, 23]'
        assert cut(self.sets['Warm'], F(0)) == '(-∞, ∞)'
        assert cut(self.sets['Quiet'], F(1)) == '[]'

    def test_cli(self: Self) -> None:
        """Run fuzzy set commands."""
        for op, args, expected in [
            ('degree', ['Warm', 'and', 'not', 'Hot', 'at', '24'], '3/5'),
            ('degree', ['Cool', 'at', '-1/2'], '1'),
            ('degree', ['Warm and Hot', 'at', '24'], '2/5'),
            ('cut', ['Warm', 'at', '0.5'], '[15, 25]'),
        ]:
            assert cli_output('fuzzy', op, FILE, *args) == expected + '\n'
        assert 'triangle' in cli_output('fuzzy', 'report', FILE)
        for bad in ['-0.1', '1.01', '3/0']:
            cli_error('fuzzy', 'cut', FILE, 'Warm', 'at', bad)
        assert cli_output('prove', FILE).count('PROVED goal') == 10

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

    def test_fractional(self: Self) -> None:
        """Preserve fractional grades."""
        source = BASE.replace('10, 20, 30', '-1/2, 0, 1.5')
        facts = parse(source)[1]
        assert hasattr(facts, 'schema')
        spec = facts.schema['fuzzy']['Comfort']['sets']['Warm']
        assert membership(spec, '-1/4') == F(1, 2)
        assert membership(spec, '1/2') == F(2, 3)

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

    def test_precedence(self: Self) -> None:
        """Check fuzzy operator precedence."""
        assert degree(self.sets, 'Warm or Hot and Cool', '24', []) == F(3, 5)
        assert degree(self.sets, '(Warm or Hot) and Cool', '24', []) == 0
        assert degree(self.sets, 'not not Warm', '24', []) == F(3, 5)

    def test_refutation(self: Self) -> None:
        """Refute a false membership assertion."""
        source = BASE + 'prove:\n  - degree(Warm, 24) = 1\n'
        out = cli_output('prove', '-', source=source, expected=1)
        assert 'REFUTED goal' in out
        assert '"left": "3/5"' in out

    def test_repl(self: Self) -> None:
        """Inspect membership interactively."""
        assert 'expected report' in cli_error('repl', FILE, source=':fuzzy invalid\n')
        out = run_script('fuzzy', FILE)
        assert '3/5\n2/5\n3/5\n[15, 25]\n[Cafe, Library]' in out

    @pytest.mark.parametrize(
        ('expression', 'engine', 'decimal', 'exact'),
        [
            ('degree(Warm, 24)', 'fuzzy', '0.6', '3/5'),
            ('probability(Warm)', 'probability', '0.25', '1/4'),
        ],
    )
    def test_sdk_selection(
        self: Self,
        expression: str,
        engine: str,
        decimal: str,
        exact: str,
    ) -> None:
        """
        Distinguish membership from event probability for the same name.

        Parameters
        ----------
        expression : str
            Request using Warm in the shared ontology.
        engine : str
            Expected SDK engine.
        decimal : str
            Exact threshold written as a decimal.
        exact : str
            Expected reduced fraction.
        """
        result = v1.infer('evaluate', expression, file=FILE)
        assert result == v1.infer('evaluate', expression, file=FILE, engine=engine)
        assert result['engines'] == [engine]
        assert result['value'] == exact
        for operator, status in [('≥', 'PROVED'), ('>', 'REFUTED')]:
            claim = v1.infer('prove', f'{expression} {operator} {decimal}', file=FILE)
            assert claim['engines'] == [engine]
            assert claim['status'] == status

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
        forecast = 'forecast: probability(Warm)'
        with pytest.raises(ValueError, match='separate expressions'):
            parse(SRC.replace(forecast, forecast + ' + degree(Warm, 24)'))

    def test_standalone(self: Self) -> None:
        """Check standalone membership operations."""
        src = BASE + 'prove:\n  - 3/5 =\n      degree(Warm, 24)\n'
        facts = parse(src)[1]
        assert hasattr(facts, 'schema')
        schema = facts.schema
        assert schema['fuzzy']['Comfort']['proofs'][0]['status'] == 'PROVED'
        assert 'probability' not in schema
        assert v1.check(source=src)['valid']

    def test_table(self: Self) -> None:
        """Read tabular membership data."""
        assert degree(self.sets, 'Quiet', 'Library', []) == F(9, 10)
        with pytest.raises(ValueError, match='unlisted'):
            degree(self.sets, 'Quiet', 'Office', [])

    # !SECTION


@InvalidInputSuite.cases(
    [
        (
            'degree(Unknown, 20)',
            f'line {len(EVALUATION.splitlines())}: unknown fuzzy set',
        ),
        ('degree(Warm and, 21)', 'incomplete fuzzy expression'),
        ('degree((Warm, 10)', 'unclosed fuzzy expression'),
        ('degree(Warm or Quiet, 19)', 'unlisted fuzzy member'),
        ('degree(Warm Hot, 20)', 'unexpected token'),
        ('degree(Hot, xyz)', 'exact rational number'),
        ('degree(Hot, 1/0)', 'zero denominator'),
    ],
)
class TestInvalidExpressions(InvalidInputSuite):
    """Reject invalid membership expressions at the evaluation line."""

    prefix = EVALUATION


@InvalidParseSuite.cases(
    [
        ('version: 1', compatibility_header(26), 'unknown section fuzzy'),
        ('9/10', '1.1', 'membership degree must be in [0, 1]'),
        ('9/10', '-1/10', 'membership degree must be in [0, 1]'),
        ('9/10', '1/0', 'zero denominator'),
        ('triangle', 'bell', 'expected triangle'),
        ('10, 20, 30', '1/0, 20, 30', 'zero denominator'),
        ('10, 20, 30', '10, 10, 20', 'increasing breakpoints'),
        ('10, 20, 30', '10, 30', 'increasing breakpoints'),
        ('20, 30', '20, 10', 'increasing breakpoints'),
        ('Quiet:', 'and:', 'invalid fuzzy set name'),
        ('Cafe:', 'Library:', 'duplicate key Library'),
    ],
)
class TestInvalidFuzzySets(InvalidParseSuite):
    """Reject malformed set declarations."""

    example = BASE, FILE


# !SECTION
