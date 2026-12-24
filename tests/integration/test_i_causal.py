"""
:mod:`tests.integration.test_i_causal` module.

Test conditioning and intervention in causal models.

Notes
-----
Cover confounding, hidden variables and evidence with zero support.
"""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from typing import Self

import pytest

from modellang_core import parse
from modellang_core.causal import worlds
from modellang_core.probability import Engine, engine
from tests.support.cli import invoke
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/probability/causal.model'
SRC = FILE.read_text(encoding='utf8')
GRAPH = SRC.split('evaluate:')[0]


# !SECTION


# SECTION: FIXTURES


def calculator(src: str = GRAPH) -> Engine:
    """
    Build the calculation engine for a causal example.

    Parameters
    ----------
    src : str, optional
        Source text to interpret.

    Returns
    -------
    Engine
        Calculator bound to the example graph.
    """
    name, facts, _, _ = parse(src)
    assert hasattr(facts, 'schema')
    return engine(facts.schema, name)


# !SECTION


# SECTION: TESTS


class TestCausal:
    """Exercise conditioning and intervention in causal models."""

    def test_confounding(self: Self) -> None:
        """Distinguish confounding from a causal effect."""
        e = calculator(SRC)
        assert isinstance(e.data['evaluations'], dict)
        assert isinstance(e.data['proofs'], list)
        assert [x['value'] for x in e.data['evaluations'].values()] == [
            '3/4',
            '3/5',
            '2/5',
            '3/5',
            '1/5',
        ]
        assert [x['status'] for x in e.data['proofs']] == ['PROVED'] * 7
        assert e.value('causal(Shop, Demand given Promotion)') == F(3, 4)
        assert e.value('causal(Shop, Demand given do(Promotion))') == F(1, 2)

    def test_world_mass(self: Self) -> None:
        """Check the total mass of enumerated worlds."""
        graphs = calculator().data['causal']
        assert isinstance(graphs, dict)
        graph = graphs['Shop']
        for bits in product((None, 0, 1), repeat=3):
            fixed = {
                k: v
                for k, v in zip(graph['order'], bits, strict=False)
                if v is not None
            }
            rows = list(worlds(graph, fixed))
            assert sum(p for _, p in rows) == 1
            assert all(fixed.items() <= row.items() for row, _ in rows)

    def test_order_and_mixed_evidence(self: Self) -> None:
        """Handle reordered queries and mixed evidence."""
        e = calculator(GRAPH.replace('      Demand: 1/2\n', '') + '      Demand: 1/2\n')
        assert e.value('causal(Shop, Sale given do(Promotion), Demand)') == F(9, 10)
        assert e.value('causal(Shop, Sale given do(not Demand), do(Promotion))') == F(
            3,
            10,
        )
        assert e.value('causal(Shop, Sale)') == F(1, 2)

    def test_zero_support(self: Self) -> None:
        """Handle conditioning events with zero support."""
        e = calculator(GRAPH.replace('0: 1/4', '0: 0'))
        assert e.value('causal(Shop, Sale given do(Promotion))') == F(3, 5)
        with pytest.raises(ValueError, match='no observational support'):
            e.value('effect(Shop, Promotion on Sale)')
        with pytest.raises(ValueError, match='zero probability'):
            e.value('causal(Shop, Sale given Promotion, not Demand)')

    def test_hidden(self: Self) -> None:
        """Check the effect of hidden variables."""
        e = calculator(
            GRAPH.replace('    variables:', '    hidden: [Demand]\n    variables:'),
        )
        assert e.value('causal(Shop, Sale given do(Promotion))') == F(3, 5)
        for expr in (
            'effect(Shop, Promotion on Sale)',
            'causal(Shop, Demand)',
            'causal(Shop, Sale given do(Demand))',
            'adjusted(Shop, Sale given Promotion)',
        ):
            with pytest.raises(ValueError, match='hidden'):
                e.value(expr)

    def test_unconfounded(self: Self) -> None:
        """Check adjustment without confounding."""
        e = calculator(GRAPH.replace('1/4', '1/2').replace('3/4', '1/2'))
        assert e.value('causal(Shop, Sale given Promotion)') == e.value(
            'causal(Shop, Sale given do(Promotion))',
        )
        assert e.value('effect(Shop, Demand on Promotion)') == 0

    def test_negative_effect(self: Self) -> None:
        """Preserve the sign of a negative effect."""
        e = calculator(
            GRAPH.replace('01: 3/10', '01: 0').replace('11: 9/10', '11: 1/2'),
        )
        assert e.value('effect(Shop, Promotion on Sale)') == F(-3, 20)

    def test_mediation(self: Self) -> None:
        """Check a mediated causal effect."""
        src = (
            GRAPH.split('    variables:')[0]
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
        e = calculator(src)
        assert e.value('effect(Shop, X on Y)') == F(3, 5)
        assert e.value('causal(Shop, Y given do(X), do(not M))') == F(1, 5)

    def test_bad_graphs(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject malformed causal graphs.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        for a, b in [
            ('Demand: 1/2', 'Demand given Sale:\n        0: 1/2\n        1: 1/2'),
            ('1/2', '2'),
            ('3/4', '1/0'),
            ('Demand, Promotion', 'Demand, Demand'),
            ('given Demand:', 'given Missing:'),
            ('        11: 9/10\n', ''),
            ('01:', '02:'),
            ('01:', '1:'),
            ('variables:', 'hidden: [Missing]\n    variables:'),
            ('version: 1', compatibility_header(26)),
        ]:
            with subtests.test(b=b), pytest.raises(ValueError):
                calculator(GRAPH.replace(a, b))
        with pytest.raises(ValueError, match='at most 12'):
            calculator(GRAPH + ''.join(f'      V{i}: 0\n' for i in range(10)))

    def test_bad_queries(
        self: Self,
        subtests: pytest.Subtests,
    ) -> None:
        """
        Reject invalid causal requests.

        Parameters
        ----------
        subtests : pytest.Subtests
            Report each case independently.
        """
        e = calculator()
        for expr in (
            'causal(Shop, Bad)',
            'causal(Bad, Sale)',
            'causal(Shop, Sale given Demand, do(not Demand))',
            'effect(Shop, Sale on Sale)',
            'adjusted(Shop, Sale given do(Demand))',
            'causal(Shop, Sale given )',
            'causal(Shop, Sale given do(X))',
        ):
            with subtests.test(expr=expr), pytest.raises(ValueError):
                e.value(expr)

    def test_refutation(self: Self) -> None:
        """Refute a false causal claim."""
        result = calculator().result('effect(Shop, Promotion on Sale) = 1/2', True)
        assert result['status'] == 'REFUTED'
        assert isinstance(result['trace'], list)
        assert result['trace'][0]['treated']['parents'] == ['Demand']
        assert result['trace'][0]['untreated']['interventional'] == '2/5'

    def test_two_graphs(self: Self) -> None:
        """Keep two causal graphs separate."""
        e = calculator(GRAPH + '  Second:\n    variables:\n      Sale: 1/4\n')
        assert e.value('causal(Shop, Sale) - causal(Second, Sale)') == F(1, 4)

    def test_cli(self: Self) -> None:
        """Run causal queries through the CLI."""
        assert 'Demand → Promotion' in invoke('causal', 'report', str(FILE))[1]
        for op, expr, result in [
            ('query', 'Sale given Promotion', '3/4'),
            ('query', 'Sale given do(Promotion)', '3/5'),
            ('adjusted', 'Sale given Promotion', '3/5'),
            ('effect', 'Promotion on Sale', '1/5'),
        ]:
            code, out, err = invoke('causal', op, str(FILE), 'Shop', *expr.split())
            assert (code, err, out.splitlines()[0]) == (0, '', result)
            assert 'usage: model causal ' + op in invoke('causal', op, '--help')[1]
        assert invoke('causal', 'query', str(FILE), 'Shop', 'Missing')[0] == 2
        assert invoke('prove', str(FILE))[1].count('PROVED goal') == 7

    def test_repl(self: Self) -> None:
        """Inspect causal results interactively."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/causal.repl').read_text(),
        )
        assert (code, err) == (0, '')
        for phrase in [
            'observed = 3/4',
            'promoted = 3/5',
            'causal_effect = 1/5',
            '"parents": ["Demand"]',
        ]:
            assert phrase in out


# !SECTION
