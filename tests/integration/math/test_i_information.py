"""
:mod:`tests.integration.math.test_i_information` module.

Test information measures on finite distributions.

Notes
-----
Compare independent and identical events and reject invalid tables.
"""

import subprocess
import sys
from collections.abc import Callable
from fractions import Fraction as F
from math import log2
from typing import Self, SupportsFloat

import pytest

from modellang_core import v1
from modellang_core.math import information
from tests import EXAMPLES
from tests.support import InvalidInputSuite, checked_field
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.examples import InvalidParseSuite, probability_engine
from tests.support.repl import run_script

# SECTION: CONSTANTS


FILE = EXAMPLES / 'probability/information.model'
SRC = FILE.read_text(encoding='utf-8')
BASE = SRC.split('evaluate:')[0]


# !SECTION


# SECTION: TESTS


class TestIndependentCalculators:
    """Reject even deferred dependencies on the sibling calculator."""

    @pytest.mark.parametrize('blocked', ['probability', 'information'])
    def test_isolated_import(
        self: Self,
        blocked: str,
    ) -> None:
        """
        Evaluate the same fair bit with the other module unavailable.

        Parameters
        ----------
        blocked : str
            Sibling module excluded from the fresh interpreter.
        """
        script = """
import sys
from fractions import Fraction
from types import SimpleNamespace

blocked = sys.argv[1]
sys.modules['modellang_core.math.' + blocked] = None
data = dict(variables={'X': {'0': '1/2', '1': '1/2'}}, weights={}, bayesian={})
schema = dict(namespace='S', probability={'S': data})
if blocked == 'probability':
    from modellang_core.math.information import describe
    program = ('S', SimpleNamespace(schema=schema), [], [])
    assert describe(program, ['entropy', 'X']) == '1 bit'
else:
    from modellang_core.math.probability import engine
    calculator = engine(schema, 'S')
    assert calculator.value('expectation(X)') == Fraction(1, 2)
    assert calculator.result('entropy(X) = 1', True)['status'] == 'PROVED'
"""
        subprocess.run([sys.executable, '-c', script, blocked], check=True)


class TestInformation:
    """Exercise information measures on finite distributions."""

    def test_channel(self: Self) -> None:
        """Measure information through a channel."""
        data = probability_engine(SRC).data
        evaluations = checked_field(data, 'evaluations', dict)
        proofs = checked_field(data, 'proofs', list)
        variables = checked_field(data, 'variables', dict)
        values = [v['value'] for v in evaluations.values()]
        assert values == ['1', '3/2', '2', '1/2', '1/2', '1/2']
        assert [x['status'] for x in proofs] == ['PROVED'] * 10
        assert v1.check(source=SRC)['valid']
        assert variables['Y'] == {'0': '1/4', '1': '1/4', '2': '1/2'}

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

    @pytest.mark.parametrize('operation', ['joint-entropy', 'mutual-information'])
    def test_grouped_events(
        self: Self,
        operation: str,
    ) -> None:
        """
        Keep conjunctions inside either operand of a symmetric measure.

        Parameters
        ----------
        operation : str
            Command taking two events separated by and.
        """
        weather = EXAMPLES / 'probability/weather.model'
        command = ('information', operation, weather)
        assert cli_output(*command, 'Warm and Clear', 'and', 'Overcast') == '1 bit\n'
        for pair in ('(Warm and Clear) and Overcast', 'Overcast and (Warm and Clear)'):
            assert cli_output(*command, *pair.split()) == '1 bit\n'
            script = f':load {weather}\n:information {operation} {pair}\n'
            assert cli_output('repl', source=script) == '1 bit\n'

    def test_identity(self: Self) -> None:
        """Measure information shared with an identical variable."""
        engine = probability_engine(BASE)
        assert engine.value('conditional_entropy(Y given Y)') == 0
        assert engine.value('information_gain(Y given Y)') == F(3, 2)
        assert engine.result('entropy(Y) = 1', True)['status'] == 'REFUTED'

    def test_independent(self: Self) -> None:
        """Check independence using mutual information."""
        engine = probability_engine(
            BASE.split('      0, 0')[0]
            + """      0, 0, 1/15
      0, 1, 4/15
      1, 0, 2/15
      1, 1, 8/15
""",
        )
        assert engine.value('mutual_information(X,Y)') == 0
        assert engine.value('conditional_entropy(X given Y)') == engine.value(
            'entropy(X)',
        )

    def test_irrational(self: Self) -> None:
        """Preserve symbolic logarithms."""
        engine = probability_engine(
            FILE.with_name('dice.model').read_text(encoding='utf8'),
        )
        assert 'log' in str(engine.value('entropy(Die)'))
        assert engine.result('entropy(Die) > 5/2', True)['status'] == 'PROVED'
        assert engine.result('entropy(Die) = 2.585', True)['status'] == 'REFUTED'

    @pytest.mark.parametrize(
        ('replacement', 'location', 'reason'),
        [
            ('bad, 2, 1/4', 'bad, 2, 1/4', 'exact rational'),
            ('0, 1/0, 1/4', '0, 1/0, 1/4', 'zero denominator'),
            ('0, 2, -1/4', '0, 2, -1/4', 'probability outside'),
            ('0, 2, 1/3', 'distribution[4]{X,Y,probability}:', 'found 13/12'),
        ],
    )
    def test_joint_diagnostics(
        self: Self,
        replacement: str,
        location: str,
        reason: str,
    ) -> None:
        """
        Distinguish invalid cells from invalid probability totals.

        Parameters
        ----------
        replacement : str
            Row replacing a channel outcome.
        location : str
            Expected row or table header.
        reason : str
            Diagnostic fragment identifying the invalid value.
        """
        source = SRC.replace('0, 2, 1/4', replacement)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        assert reason in error['message']
        assert source.splitlines()[error['line'] - 1].strip() == location

    def test_repl(self: Self) -> None:
        """Inspect information measures interactively."""
        out = run_script('information', FILE)
        assert 'gain = 1/2 bits' in out
        assert ':information entropy X' in out

    def test_uniform(self: Self) -> None:
        """Calculate entropy for a uniform distribution."""
        entropy: Callable[[list[F]], SupportsFloat] = information.entropy
        for n in range(1, 33):
            assert float(entropy([F(1, n)] * n)) == pytest.approx(log2(n), abs=5e-8)
        assert entropy([F(0), F(1)]) == 0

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

    def test_worlds(self: Self) -> None:
        """Compute measures over weighted worlds."""
        engine = probability_engine("""ontology: Signal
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
        assert engine.value('entropy(A)') == 1
        assert engine.value('joint_entropy(A,B)') == 1
        assert engine.value('conditional_entropy(A given B)') == 0
        assert engine.value('mutual_information(A,B)') == 1
        assert engine.value('entropy(A and not B)') == 0


@InvalidInputSuite.cases(
    [
        ('entropy(X,Y)', 'expected entropy(X)'),
        ('entropy(Z)', 'expected a declared variable or weighted event'),
        ('joint_entropy(X)', 'expected joint_entropy(X,Y)'),
        ('conditional_entropy(X,Y)', 'expected conditional_entropy(X given Y)'),
        ('information_gain(X given )', 'expected information_gain(X given Y)'),
    ],
)
class TestInvalidMeasures(InvalidInputSuite):
    """Reject invalid information requests in the evaluation block."""

    prefix = BASE + 'evaluate:\n  invalid: '


@InvalidParseSuite.cases(
    [
        ('[4]', '[٤]', 'expected distribution'),
        ('[4]', '[5]', 'expected distribution'),
        ('X,Y', 'X,X', 'distinct unused names'),
        ('1, 1,', '0, 0,', 'duplicate joint outcome'),
        ('1/4', '1/3', 'joint probabilities must sum'),
        ('1/4', '-1/4', 'probability outside'),
        ('0, 2,', '2,', 'expected two numeric outcomes'),
    ],
)
class TestInvalidProbabilityTables(InvalidParseSuite):
    """Reject invalid probability tables."""

    example = BASE, FILE


# !SECTION
