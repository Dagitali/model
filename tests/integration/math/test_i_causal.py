"""
:mod:`tests.integration.math.test_i_causal` module.

Test conditioning and intervention in causal models.

Notes
-----
Cover confounding, hidden variables, and evidence with zero support.
"""

from collections.abc import Callable, Iterator
from fractions import Fraction as F
from itertools import product
from typing import Self

import pytest

from modellang_core import parse
from modellang_core.logic.horn import Program
from modellang_core.math import causal
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.examples import InvalidParseSuite, probability_engine
from tests.support.headers import compatibility_header
from tests.support.repl import run_script
from tests.support.subtests import SubtestSuite

# SECTION: TYPE ALIASES


type Assignment = dict[str, int]


# !SECTION


# SECTION: CONSTANTS


worlds: Callable[[dict[str, object], Assignment], Iterator[tuple[Assignment, F]]] = (
    causal.worlds
)
describe: Callable[[Program, list[str]], str] = causal.describe
FILE = EXAMPLES / 'probability/causal.model'
SRC = FILE.read_text(encoding='utf-8')
GRAPH = SRC.partition('evaluate:')[0]


# !SECTION


# SECTION: TESTS


class TestCausal(SubtestSuite):
    """Exercise conditioning and intervention in causal models."""

    def test_bad_queries(self: Self) -> None:
        """Reject invalid causal requests."""
        engine = probability_engine(GRAPH)
        for expr, reason in [
            ('causal(Shop, Bad)', 'unknown causal variable Bad'),
            ('causal(Bad, Sale)', 'expected a declared causal graph'),
            ('causal(Shop, Sale given Demand, do(not Demand))', 'repeated assignment'),
            ('effect(Shop, Sale on Sale)', 'expected distinct TREATMENT'),
            ('adjusted(Shop, Sale given do(Demand))', 'expected OUTCOME given'),
            ('causal(Shop, Sale given )', 'unknown causal variable'),
            ('causal(Shop, Sale given do(X))', 'unknown causal variable X'),
        ]:
            with self.subtests.test(expr=expr), pytest.raises(ValueError, match=reason):
                engine.value(expr)

    def test_cli(self: Self) -> None:
        """Run causal queries through the CLI."""
        assert 'Demand → Promotion' in cli_output('causal', 'report', FILE)
        for op, expr, result in [
            ('query', 'Sale given Promotion', '3/4'),
            ('query', 'Sale given do(Promotion)', '3/5'),
            ('query', 'Sale given do(Promotion), not Demand', '3/10'),
            ('adjusted', 'Sale given Promotion', '3/5'),
            ('adjusted', 'Sale given not Promotion', '2/5'),
            ('effect', 'Promotion on Sale', '1/5'),
        ]:
            out = cli_output('causal', op, FILE, 'Shop', *expr.split())
            assert out.splitlines()[0] == result
        cli_error('causal', 'query', FILE, 'Shop', 'Missing')
        assert cli_output('prove', FILE).count('PROVED goal') == 7

    def test_confounding(self: Self) -> None:
        """Distinguish confounding from a causal effect."""
        engine = probability_engine(SRC)
        results = checked_field(engine.data, 'evaluations', dict).values()
        proofs = checked_field(engine.data, 'proofs', list)
        assert [r['value'] for r in results] == ['3/4', '3/5', '2/5', '3/5', '1/5']
        assert [p['status'] for p in proofs] == ['PROVED'] * 7
        assert engine.value('causal(Shop, Demand given Promotion)') == F(3, 4)
        assert engine.value('causal(Shop, Demand given do(Promotion))') == F(1, 2)

    @pytest.mark.parametrize(
        ('original', 'replacement', 'declaration'),
        [
            ('given Demand:', 'given Missing:', 'Promotion given Missing:'),
            ('source:', 'unexpected:', 'unexpected:'),
            ('1/2', '2', 'Demand: 2'),
            ('3/4', '1/0', '1: 1/0'),
            (
                'Demand: 1/2',
                'Demand given Sale:\n        0: 1/2\n        1: 1/2',
                'Sale given Demand, Promotion:',
            ),
        ],
    )
    def test_graph_diagnostic(
        self: Self,
        original: str,
        replacement: str,
        declaration: str,
    ) -> None:
        """
        Locate a graph error at the declaration that introduced it.

        Parameters
        ----------
        original, replacement : str
            Source fragment and its invalid replacement.
        declaration : str
            Expected start of the offending declaration.
        """
        source = GRAPH.replace(original, replacement, 1)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        line = source.splitlines()[error['line'] - 1]
        assert line == error['source']
        assert line[error['column'] - 1 :].startswith(declaration)

    def test_hidden(self: Self) -> None:
        """Check the effect of hidden variables."""
        source = GRAPH.replace('    variables:', '    hidden: [Demand]\n    variables:')
        assert 'hidden Demand' in describe(parse(source), ['report'])
        engine = probability_engine(source)
        assert engine.value('causal(Shop, Sale given do(Promotion))') == F(3, 5)
        for expr in (
            'effect(Shop, Promotion on Sale)',
            'causal(Shop, Demand)',
            'causal(Shop, Sale given do(Demand))',
            'adjusted(Shop, Sale given Promotion)',
        ):
            with pytest.raises(ValueError, match='hidden'):
                engine.value(expr)

    def test_mediation(self: Self) -> None:
        """Check a mediated causal effect."""
        src = (
            GRAPH.partition('    variables:')[0]
            + """    variables:
      X: 0.5
      M given X:
        0: 0
        1: 1
      Y given M:
        0: 1/5
        1: 4/5
"""
        )
        engine = probability_engine(src)
        assert engine.value('effect(Shop, X on Y)') == F(3, 5)
        assert engine.value('causal(Shop, Y given do(X), do(not M))') == F(1, 5)

    def test_negative_effect(self: Self) -> None:
        """Preserve the sign of a negative effect."""
        engine = probability_engine(
            GRAPH.replace('01: 3/10', '01: 0').replace('11: 9/10', '11: 1/2'),
        )
        assert engine.value('effect(Shop, Promotion on Sale)') == F(-3, 20)

    def test_order_and_mixed_evidence(self: Self) -> None:
        """Handle reordered queries and mixed evidence."""
        demand = '      Demand: 1/2\n'
        value = probability_engine(GRAPH.replace(demand, '') + demand).value
        assert value('causal(Shop, Sale given do(Promotion), Demand)') == F(9, 10)
        mixed = 'causal(Shop, Sale given do(not Demand), do(Promotion))'
        assert value(mixed) == F(3, 10)
        assert value('causal(Shop, Sale)') == F(1, 2)

    def test_refutation(self: Self) -> None:
        """Refute a false causal claim."""
        result = probability_engine(GRAPH).result(
            'effect(Shop, Promotion on Sale) = 1/2',
            True,
        )
        assert result['status'] == 'REFUTED'
        step = checked_field(result, 'trace', list)[0]
        assert checked_field(step, 'treated', dict)['parents'] == ['Demand']
        assert checked_field(step, 'untreated', dict)['interventional'] == '2/5'

    def test_repl(self: Self) -> None:
        """Inspect causal results interactively."""
        out = run_script('causal', FILE)
        assert 'observed = 3/4' in out
        assert 'promoted = 3/5' in out
        assert 'causal_effect = 1/5' in out
        assert '"parents": ["Demand"]' in out

    def test_two_graphs(self: Self) -> None:
        """Keep two causal graphs separate."""
        second = '  Second:\n    variables:\n      Sale: 1/4\n'
        weather = 'worlds:\n  Day:\n    weight: 1\n    facts: [Clear]\n'
        source = GRAPH + second + weather + 'evaluate:\n  clear: probability(Clear)\n'
        engine = probability_engine(source)
        assert 'clear' in checked_field(engine.data, 'evaluations', dict)
        report = describe(parse(source), ['report'])
        assert 'Second — Sale' in report
        assert report.count('  source ') == 1
        assert 'clear =' not in report
        assert engine.value('causal(Shop, Sale) - causal(Second, Sale)') == F(1, 4)

    def test_unconfounded(self: Self) -> None:
        """Check adjustment without confounding."""
        engine = probability_engine(GRAPH.replace('1/4', '1/2').replace('3/4', '1/2'))
        assert engine.value('causal(Shop, Sale given Promotion)') == engine.value(
            'causal(Shop, Sale given do(Promotion))',
        )
        assert engine.value('effect(Shop, Demand on Promotion)') == 0

    def test_world_mass(self: Self) -> None:
        """Check the total mass of enumerated worlds."""
        graph = checked_field(probability_engine(GRAPH).data, 'causal', dict)['Shop']
        order = graph['order']
        for bits in product((None, 0, 1), repeat=len(order)):
            fixed = {k: v for k, v in zip(order, bits, strict=True) if v is not None}
            rows = list(worlds(graph, fixed))
            assert sum(p for _, p in rows) == 1
            assert all(fixed.items() <= row.items() for row, _ in rows)

    def test_zero_support(self: Self) -> None:
        """Handle conditioning events with zero support."""
        engine = probability_engine(GRAPH.replace('0: 1/4', '0: 0'))
        assert engine.value('causal(Shop, Sale given do(Promotion))') == F(3, 5)
        with pytest.raises(ValueError, match='no observational support'):
            engine.value('effect(Shop, Promotion on Sale)')
        with pytest.raises(ValueError, match='zero probability'):
            engine.value('causal(Shop, Sale given Promotion, not Demand)')


@InvalidParseSuite.cases(
    [
        (
            'Demand: 1/2',
            'Demand given Sale:\n        0: 1/2\n        1: 1/2',
            'causal cycle',
        ),
        ('1/2', '2', 'probability outside [0,1]'),
        ('3/4', '1/0', 'zero denominator'),
        ('Demand, Promotion', 'Demand, Demand', 'duplicate parent'),
        ('given Demand:', 'given Missing:', 'unknown parent Missing'),
        ('        11: 9/10\n', '', 'incomplete conditional table for Sale'),
        ('01:', '02:', 'expected one bit per parent'),
        ('01:', '1:', 'expected one bit per parent'),
        ('variables:', 'hidden: [Missing]\n    variables:', 'invalid hidden variables'),
        ('version: 1', compatibility_header(26), 'unknown section causal'),
        (
            'variables:',
            'variables:\n' + ''.join(f'      V{i}: 0\n' for i in range(10)),
            'at most 12',
        ),
    ],
)
class TestInvalidCausalGraphs(InvalidParseSuite):
    """Reject malformed graphs before evaluating any queries."""

    example = GRAPH, None


# !SECTION
