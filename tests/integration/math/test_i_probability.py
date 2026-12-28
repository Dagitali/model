"""
:mod:`tests.integration.math.test_i_probability` module.

Test finite probability and symbolic event identities.

Notes
-----
Distinguish zero probability from impossibility.
"""

from fractions import Fraction as F
from pathlib import Path
from typing import Self

import pytest

from modellang_core import (
    Database,
    decode_probability,
    encode_probability,
    parse,
    serialize,
)
from tests import EXAMPLES, ROOT
from tests.support import InvalidInputSuite, checked_field
from tests.support.cli import cli_error, cli_output, invoke_json
from tests.support.examples import probability_engine
from tests.support.headers import compatibility_header
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


PROBABILITY_DIR = EXAMPLES / 'probability'
WEATHER = (PROBABILITY_DIR / 'weather.model').read_text(encoding='utf-8')
DICE = (PROBABILITY_DIR / 'dice.model').read_text(encoding='utf-8')
FACTORY = (PROBABILITY_DIR / 'manufacturing.model').read_text(encoding='utf-8')
IDENTITIES = (PROBABILITY_DIR / 'identities.model').read_text(encoding='utf-8')
CLAIMS = (PROBABILITY_DIR / 'claims.model').read_text(encoding='utf-8')
EVENT_QUERY = 'SELECT ?event FROM Weather WHERE probability(?event) >= 0.50 ORDER BY probability(?event) DESC'

INVALID_INPUTS = [
    (DICE.replace('distribution[6]', 'distribution[7]'), 'expected distribution'),
    (DICE.replace('2, 1/6', '1, 1/6'), 'duplicate outcome'),
    (DICE.replace('3, 1/6', '3, 0'), 'distribution probabilities must sum'),
    (DICE.replace('1/6', '1/0'), 'zero denominator'),
    (WEATHER.replace('0.20', '0.21'), 'world weights must sum'),
    (WEATHER.replace('0.20', '-0.20'), 'probability outside'),
    (WEATHER.replace('    weight: 0.20\n', ''), 'requires a weight'),
    (WEATHER.replace('complete', 'open'), 'undetermined at Sunny'),
    (
        WEATHER.replace('given Overcast', 'given Absent'),
        'conditional probability undefined',
    ),
    (FACTORY.replace('0.02', '1.01'), 'probability outside'),
    (FACTORY.replace('0.95', '0').replace('0.05', '0'), 'zero-probability evidence'),
    (FACTORY.replace('        not Defective: 0.05\n', ''), 'require both branches'),
    (FACTORY.replace('- Alarm', '- Other'), 'missing or repeated evidence'),
]

# !SECTION


# SECTION: TESTS


@InvalidInputSuite.cases(INVALID_INPUTS, ids=[reason for _, reason in INVALID_INPUTS])
class TestInvalidProbabilities(InvalidInputSuite):
    """Reject malformed distributions, world weights, and Bayesian inputs."""


class TestProbability:
    """Exercise finite probability and symbolic event identities."""

    def test_approximation(self: Self) -> None:
        """Check approximate numeric output."""
        file = PROBABILITY_DIR / 'manufacturing.model'
        args = ('probability', 'explain', file, 'posterior(Manufacturing)')
        exact = invoke_json(dict, *args)
        assert 'approximation' not in exact
        result = invoke_json(dict, *args, '--digits', '6')
        assert result['approximation']['value'] == '0.279412'
        assert result['value'] == '19/68'
        assert result['trace'] == exact['trace']
        for digits in ('0', '101'):
            assert 'significant digits' in cli_error(*args, '--digits', digits)

    def test_cached_mass(self: Self) -> None:
        """Keep returned world evidence independent of cached event masses."""
        engine = probability_engine(WEATHER)
        expression = 'probability(Raining)'
        first = engine.result(expression)
        worlds = checked_field(first['trace'][0], 'worlds', dict)
        expected = worlds.copy()
        assert expected
        worlds.clear()
        again = engine.result(expression)
        assert again['value'] == first['value'] == '1/5'
        assert again['trace'][0]['worlds'] == expected

    def test_claims(self: Self) -> None:
        """Check probabilistic proof obligations."""
        facts = parse(CLAIMS)[1]
        assert not facts and hasattr(facts, 'schema')
        claims = facts.schema['probability']['Interpretations']['claims']
        assert len({item['expression'] for item in claims.values()}) == 9
        assert all(not item['asserted'] for item in claims.values())
        with Database(':memory:') as db:
            db.load(CLAIMS)
            assert db.proof(1) == {}
            exported = db.export('Interpretations', fmt='json')
            assert isinstance(exported, dict)
            ir = checked_field(exported, 'ir', dict)
            assert ir['probability']['Interpretations']['claims'] == claims

    def test_combined(self: Self) -> None:
        """Combine probability and other reasoning modes."""
        s = DICE.replace(
            'evaluate:',
            'classes:\n  - Person\ninstances:\n  Ada: Person\nevaluate:\n  sumExample: 2 + 3',
        ).replace('prove:', 'prove:\n  - Ada is_a Person')
        out = cli_output('run', '-', source=s)
        assert 'sumExample = 5' in out
        assert out.count('PROVED') == 3

    def test_counterexample(self: Self) -> None:
        """Produce a counterexample to a probability claim."""
        data = probability_engine(IDENTITIES + '  - independent(A, B)\n').data
        claim = checked_field(data, 'proofs', list)[-1]
        assert claim['status'] == 'REFUTED'
        rows = claim['trace'][-1]['counterexample']

        # Sum the exact weights of rows matching each event and their joint
        # occurrence. A normalized counterexample must violate independence.
        total = a = b = joint = F(0)
        for row in rows:
            weight = F(row['weight'])
            events = row['events']
            total += weight
            a += weight * events['A']
            b += weight * events['B']
            joint += weight * (events['A'] and events['B'])
        assert total == 1
        assert joint != a * b

    def test_die_normalization(self: Self) -> None:
        """Prove the fair case before rejecting excess probability mass."""
        file = ROOT / 'modellang_core/stdlib/probability.model'
        die = file.read_text(encoding='utf-8')
        source = die + 'theorems:\n  even: probability(die,Even) = 1/2\n'
        output = cli_output('run', '-', source=source)
        assert 'PROVED theorem StdProbability.even' in output
        error = cli_error('run', '-', source=source.replace('1/6', '1/5'))
        assert 'probabilities must be nonnegative and sum to one' in error

    def test_distribution(self: Self) -> None:
        """Validate a finite probability distribution."""
        engine = probability_engine(DICE)
        assert engine.value('expectation(Die)') == F(7, 2)
        assert engine.value('variance(Die)') == F(35, 12)
        assert engine.value('standard_deviation(Die)') ** 2 == F(35, 12)

    def test_distribution_snapshot(self: Self) -> None:
        """Keep returned distributions separate from the outcome table."""
        engine = probability_engine(DICE)
        result = engine.result('expectation(Die)')
        checked_field(result['trace'][0], 'distribution', dict).clear()
        assert engine.value('expectation(Die)') == F(7, 2)

    def test_distribution_total(self: Self) -> None:
        """Locate the exact mass discrepancy on the distribution header."""
        source = DICE.replace('3, 1/6', '3, 0')
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['source'].strip() == 'distribution[6]{value,probability}:'
        assert 'sum to 1, found 5/6' in error['message']

    def test_english(self: Self) -> None:
        """Translate probability statements."""
        samples = [
            'There is a 30% chance of rain.',
            'Rain is more likely than snow.',
            'A and B are independent.',
            'Given that it is cloudy, rain is likely.',
            'The expected value of X is five.',
            'A is twice as likely as B.',
        ]
        for s in samples:
            f = encode_probability(s)
            assert encode_probability(decode_probability(f)) == f
        assert encode_probability(samples[0]) == 'probability(Raining) = 3/10'
        with pytest.raises(ValueError, match='percentage outside'):
            encode_probability('There is a 101% chance of rain.')

    def test_examples(self: Self) -> None:
        """Run the probability examples."""
        for source, diagnostic in (
            (WEATHER, 'invalid atom'),
            (FACTORY, 'unknown section bayesian'),
            (DICE, 'unknown section random_variables'),
            (IDENTITIES, 'two spaces per level'),
        ):
            cli_output('prove', '-', source=serialize(parse(source)))
            with pytest.raises(ValueError, match=diagnostic):
                parse(source.replace('version: 1', compatibility_header(20)))

    def test_history(self: Self) -> None:
        """Compare results across revisions."""
        with Database(':memory:') as db:
            created = checked_field(db.load(WEATHER), 'created', str)
            changed = (
                WEATHER.split('prove:')[0]
                .replace('0.20', '0.10')
                .replace('0.30', '0.40')
            )
            db.load(changed)
            original = db.query(EVENT_QUERY.replace(' WHERE', ' AS OF 1 WHERE'))
            assert checked_field(original, 'probabilities', dict)['Warm'] == '4/5'
            event = ('Weather', 'probability(Raining)')
            assert db.probability(*event)['value'] == '1/10'
            assert db.probability(*event, at=created)['value'] == '1/5'
            with pytest.raises(ValueError, match='world weights must sum'):
                db.load(WEATHER.replace('0.20', '0.21'))
            assert len(db.history()) == 2

    def test_independence(self: Self) -> None:
        """Check event independence."""
        source = """ontology: Coins
version: 1
modal:
  valuation: complete
worlds:
  HH:
    weight: 1/4
    facts: [A, B]
  HT:
    weight: 1/4
    facts: [A]
  TH:
    weight: 1/4
    facts: [B]
  TT:
    weight: 1/4
    facts: []
prove:
  - independent(A, B)
"""
        proofs = checked_field(probability_engine(source).data, 'proofs', list)
        assert proofs[0]['status'] == 'PROVED'

    def test_invalid_modal_expression(self: Self) -> None:
        """Reject a two-argument probability call in modal evaluation."""
        source = 'ontology: Example\nversion: 1\nevaluate:\n  p: probability(die,Even)'
        error = cli_error('run', '-', source=source)
        assert 'invalid modal expression' in error

    @pytest.mark.parametrize('plan', [True, False], ids=['plan', 'execute'])
    @pytest.mark.parametrize(
        'prefix',
        ['SELECT ', 'WHERE probability(', 'ORDER BY probability('],
        ids=['select', 'where', 'order'],
    )
    def test_mismatched_variable(
        self: Self,
        prefix: str,
        plan: bool,
    ) -> None:
        """
        Require one exact event identifier throughout the query.

        Parameters
        ----------
        prefix : str
            Clause introducing the variable to change.
        plan : bool
            Whether to request the execution plan.
        """
        query = EVENT_QUERY.replace(prefix + '?event', prefix + '?Event')
        with Database(':memory:') as db:
            db.load(WEATHER)
            with pytest.raises(ValueError, match='expected probability'):
                db.query(query, plan=plan)

    @pytest.mark.parametrize(
        ('example', 'original', 'replacement'),
        [
            (DICE, '1, 1/6', '1, 1/0'),
            (DICE, '2, 1/6', 'bad, 1/6'),
            (FACTORY, 'Defective: 0.02', 'Defective: 1.1'),
            (FACTORY, 'not Defective: 0.05', 'not Defective: -1'),
            (FACTORY, '- Alarm', '- Missing'),
            (FACTORY, '- Defective', '- Other'),
        ],
        ids=['mass', 'outcome', 'prior', 'likelihood', 'evidence', 'infer'],
    )
    def test_model_diagnostics(
        self: Self,
        example: str,
        original: str,
        replacement: str,
    ) -> None:
        """
        Identify the rejected table row or Bayesian input.

        Parameters
        ----------
        example : str
            Valid probability model.
        original : str
            Declaration to replace.
        replacement : str
            Invalid declaration to locate.
        """
        source = example.replace(original, replacement, 1)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        assert source.splitlines()[error['line'] - 1].strip() == replacement

    def test_multiple_evidence(self: Self) -> None:
        """Combine multiple observations."""
        s = FACTORY.replace(
            '    evidence:',
            '      Light:\n        Defective: 1/2\n        not Defective: 1/4\n    evidence:',
        ).replace('- Alarm', '- Alarm\n      - Light')
        with pytest.raises(ValueError, match='conditional independence'):
            parse(s)
        s = s.replace(
            '    evidence:',
            '    conditionally_independent: true\n    evidence:',
        )
        engine = probability_engine(s)
        assert engine.value('posterior(Manufacturing)') == F(38, 87)
        with pytest.raises(ValueError, match='repeated evidence'):
            parse(s.replace('- Light', '- Alarm'))

    def test_negative_evidence(self: Self) -> None:
        """Condition on negative evidence."""
        engine = probability_engine(FACTORY.replace('- Alarm', '- not Alarm'))
        assert engine.value('posterior(Manufacturing)') == F(1, 932)

    def test_open_world(self: Self) -> None:
        """Preserve uncertainty in an open model."""
        s = WEATHER.split('evaluate:')[0].replace('complete', 'open')
        engine = probability_engine(s)
        assert engine.value('probability(Raining or not Raining)') == 1
        with pytest.raises(ValueError, match='undetermined'):
            engine.value('probability(Raining)')

    def test_posterior(self: Self) -> None:
        """Calculate a posterior probability."""
        engine = probability_engine(FACTORY)
        assert engine.value('posterior(Manufacturing)') == F(19, 68)
        trace = engine.trace[-1]
        assert trace['source'] == 'Illustrative inspection model'
        steps = checked_field(trace, 'steps', list)
        assert steps[0]['normalizer'] == '17/250'

    @pytest.mark.parametrize(
        ('expression', 'expected'),
        [
            ('(posterior(Manufacturing))', '19/68'),
            ('1 - posterior(Manufacturing)', '49/68'),
        ],
    )
    def test_posterior_method(
        self: Self,
        expression: str,
        expected: str,
    ) -> None:
        """
        Recognize Bayesian updates anywhere in a calculation.

        Parameters
        ----------
        expression : str
            Calculation involving the manufacturing posterior.
        expected : str
            Exact result of the calculation.
        """
        result = probability_engine(FACTORY).result(expression)
        assert result['value'] == expected
        assert result['method'] == 'exact Bayes'

    def test_posterior_snapshot(self: Self) -> None:
        """Preserve Bayesian updates across edits to a returned trace."""
        engine = probability_engine(FACTORY)
        expression = 'posterior(Manufacturing)'
        first = engine.result(expression)
        checked_field(first['trace'][0], 'steps', list)[0]['prior'] = '0'
        second = engine.result(expression)
        assert checked_field(second['trace'][0], 'steps', list)[0]['prior'] == '1/50'

    def test_probability_cli(self: Self) -> None:
        """Preserve exact fractions across all three translation commands."""
        sentence = 'There is a 30% chance of rain.'
        formula = 'probability(Raining) = 3/10'
        english = 'The probability of rain is 3/10.'
        assert cli_output('probability', 'encode', sentence).strip() == formula
        assert cli_output('probability', 'decode', formula).strip() == english
        report = invoke_json(dict, 'probability', 'roundtrip', sentence)
        assert report == dict(formula=formula, english=english, verified=True)
        assert 'outside controlled' in cli_error('probability', 'encode', 'unknown()')
        assert 'outside reversible' in cli_error('probability', 'decode', 'unknown()')

    def test_probability_outside_condition(self: Self) -> None:
        """Allow an open event where the conditioning evidence is false."""
        engine = probability_engine("""ontology: Conditional
version: 1
worlds:
  Wet:
    weight: 1/2
    facts: [Overcast, Raining]
  Clear:
    weight: 1/2
    facts:
      - not Overcast
""")
        assert engine.result('probability(Raining given Overcast)')['value'] == '1'
        with pytest.raises(ValueError, match='undetermined at Clear'):
            engine.result('probability(Raining)')

    @pytest.mark.parametrize(
        ('weight', 'location', 'reason'),
        [
            ('-0.2', 'weight: -0.2', 'probability outside'),
            ('1/0', 'weight: 1/0', 'zero denominator'),
            ('none', 'weight: none', 'exact rational number'),
            (None, 'Rainy:', 'every world requires a weight'),
            ('0.21', 'worlds:', 'world weights must sum to 1, found 101/100'),
        ],
    )
    def test_probability_weight_location(
        self: Self,
        tmp_path: Path,
        weight: str | None,
        location: str,
        reason: str,
    ) -> None:
        """
        Locate distribution errors in the module declaring the worlds.

        Parameters
        ----------
        tmp_path : Path
            Workspace for the entry point and its imported distribution.
        weight : str or None
            Invalid replacement weight, or None to omit the field.
        location : str
            Declaration responsible for the error.
        reason : str
            Expected diagnostic fragment.
        """
        weather = tmp_path / 'weather.model'
        source = WEATHER.replace(
            '    weight: 0.20\n',
            '' if weight is None else f'    weight: {weight}\n',
        )
        weather.write_text(source, encoding='utf8')
        entry = tmp_path / 'entry.model'
        entry.write_text(
            'ontology: Root\nversion: 1\nimports:\n  w: weather.model\n',
            encoding='utf8',
        )
        (error,) = invoke_json(list, 'lint', entry, '--json', expected=2)
        assert error['code'] == 'E001'
        assert reason in error['message']
        assert Path(error['path']).samefile(weather)
        line = source.splitlines()[error['line'] - 1]
        assert line[error['column'] - 1 :] == location

    def test_probability_zero_possible(self: Self) -> None:
        """Distinguish zero probability from logical impossibility."""
        s = (
            WEATHER.split('evaluate:')[0].replace('0.20', '0').replace('0.50', '0.70')
            + 'accessibility:\n  Sunny: [Rainy]\n'
        )
        with Database(':memory:') as db:
            db.load(s)
            assert db.probability('Weather', 'probability(Raining)')['value'] == '0'
            assert (
                db.modal('Weather', 'Sunny', 'possibly Raining')['status'] == 'PROVED'
            )

    @pytest.mark.parametrize('plan', [False, True], ids=['execute', 'plan'])
    def test_query_incomplete_condition(
        self: Self,
        plan: bool,
    ) -> None:
        """
        Reject incomplete evidence before enumerating any events.

        Parameters
        ----------
        plan : bool
            Whether to request a plan instead of query results.
        """
        query = EVENT_QUERY.replace('?event)', '?event given Warm and)')
        with Database(':memory:') as db:
            db.load(WEATHER)
            with pytest.raises(ValueError, match='incomplete modal expression'):
                db.query(query, plan=plan)

    @pytest.mark.parametrize('plan', [False, True], ids=['execute', 'plan'])
    def test_query_missing_weights(
        self: Self,
        plan: bool,
    ) -> None:
        """
        Require weighted worlds before enumerating event names.

        Parameters
        ----------
        plan : bool
            Whether to plan the query without executing it.
        """
        with Database(':memory:') as db:
            db.load(DICE)
            with pytest.raises(
                ValueError,
                match='event queries require weighted worlds',
            ):
                db.query(EVENT_QUERY.replace('Weather', 'Dice'), plan=plan)

    def test_query(self: Self) -> None:
        """Query a stored probability expression."""
        facts = 'facts:\n      - Clear\n      - Warm\n      - not Snow'
        with Database(':memory:') as db:
            db.load(WEATHER.replace('facts: [Clear, Warm]', facts))
            events = db.query(EVENT_QUERY.replace('0.50', '0.00'))
            assert checked_field(events, 'probabilities', dict)['Snow'] == '0'
            assert db.query(EVENT_QUERY)['rows'] == [['Warm'], ['Clear'], ['Overcast']]
            conditional = db.query(
                EVENT_QUERY.replace('?event)', '?event given Overcast)'),
            )
            mixed = EVENT_QUERY.replace('?event)', '?event given Overcast)').replace(
                ' given ',
                ' GIVEN ',
                1,
            )
            assert db.query(mixed) == conditional
            assert conditional['probabilities'] == {'Overcast': '1', 'Warm': '3/5'}
            assert db.query(EVENT_QUERY + ' LIMIT 1')['rows'] == [['Warm']]
            assert 'plan' in db.query(EVENT_QUERY, plan=True)

    def test_query_without_events(self: Self) -> None:
        """Reject zero-mass evidence even when no candidates exist."""
        source = """ontology: Weather
version: 1
worlds:
  Only:
    weight: 1
    facts: []
modal:
  valuation: complete
"""
        with Database(':memory:') as db:
            db.load(source)
            assert db.query(EVENT_QUERY)['rows'] == []
            query = EVENT_QUERY.replace('?event)', '?event given Absent)')
            assert db.query(query, plan=True)['events'] == []
            assert db.query(query.replace('Absent', 'not Absent'))['rows'] == []
            with pytest.raises(ValueError, match='zero-probability evidence'):
                db.query(query)

    def test_revision_read(self: Self) -> None:
        """Read metadata and the weighted frame from the same stored row."""
        with Database(':memory:') as db:
            original = db.load(WEATHER)
            db.load(WEATHER)
            statements: list[str] = []
            db.conn.set_trace_callback(statements.append)
            result = db.query(EVENT_QUERY, at=1)
            assert result['recorded'] == original['created']
            assert result['version'] == 1
            assert len([sql for sql in statements if 'FROM revisions' in sql]) == 1

    def test_symbolic(self: Self) -> None:
        """Check symbolic probability identities."""
        items = checked_field(probability_engine(IDENTITIES).data, 'proofs', list)
        assert len(items) == 6
        assert all(
            i['status'] == 'PROVED' and i['method'] == 'symbolic event masses'
            for i in items
        )

    def test_weather(self: Self) -> None:
        """Calculate event probabilities for the weather example."""
        engine = probability_engine(WEATHER)
        scores = checked_field(engine.data, 'evaluations', dict)
        assert [v['value'] for v in scores.values()] == ['1/5', '4/5', '1/2', '2/5']
        assert engine.value('probability(Warm and Overcast)') == F(3, 10)
        assert engine.value('probability(Warm or Overcast)') == 1
        assert engine.value('probability(not Raining)') == F(4, 5)
        assert engine.value('(probability(Warm) - probability(Raining)) * 2') == F(6, 5)
        assert engine.result('independent(Warm, Raining)', True)['status'] == 'REFUTED'

    @pytest.mark.usefixtures('solver_timeout')
    def test_solver_timeout(self: Self) -> None:
        """Keep an inconclusive symbolic proof and its solver diagnostic."""
        source = 'ontology: Law\nversion: 1\nprove:\n  - probability(A) >= 0'
        data = probability_engine(source).data
        (claim,) = checked_field(data, 'proofs', list)
        assert claim['status'] == 'UNKNOWN'
        assert claim['trace'][-1] == {'reason': 'timeout'}


class TestStoredProbability(FileSuite):
    """Exercise probability commands on a persistent database."""

    filename = 'inspection.modeldb'

    def test_db_cli(self: Self) -> None:
        """Run database probability commands."""
        with Database(self.path, create=True) as db:
            db.load(FACTORY)
        args = ('db', 'probability', self.path, 'Quality', 'posterior(Manufacturing)')
        assert invoke_json(dict, *args, '--at', '1')['value'] == '19/68'


# !SECTION
