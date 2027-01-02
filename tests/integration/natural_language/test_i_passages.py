"""
:mod:`tests.integration.natural_language.test_i_passages` module.

Test controlled English translation and entailment.

Notes
-----
Keep goals separate from premises when checking scope and ambiguity.
"""

from typing import Self

import pytest

from modellang_core import (
    Database,
    compile_passage,
    compile_text,
    decode_passage,
    equivalent,
    parse,
)
from tests import EXAMPLES
from tests.support import InvalidInputSuite, checked_field
from tests.support.cli import cli_output, invoke, invoke_json
from tests.support.headers import compatibility_header
from tests.support.subtests import SubtestSuite

# SECTION: CONSTANTS


ROOT = EXAMPLES / 'advanced'


# !SECTION


# SECTION: FUNCTIONS


def source(text: str) -> str:
    """
    Compile a controlled passage to native MODEL source.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    str
        Generated MODEL source.
    """
    return checked_field(compile_passage(text), 'model', str)


# !SECTION


# SECTION: TESTS


class TestAdvanced(SubtestSuite):
    """Exercise controlled English translation and entailment."""

    def test_ambiguity(self: Self) -> None:
        """Check how ambiguous sentences are handled."""
        for s in (
            'He is mortal.',
            'Ada is a human. Bea is a human. She is mortal.',
            'Ada is human. Bea might be human. She is mortal.',
            'Someone is mortal.',
        ):
            code, out, err = invoke('understand', '-', source=s)
            assert (code, out) == (2, '')
            assert 'clarification required' in err

    def test_basic_grammar(self: Self) -> None:
        """Check the same positive claims in the basic line encoder."""
        model = cli_output('encode', ROOT / 'mice.txt')
        result = cli_output('prove', '-', source=model)
        assert 'PROVED Jerry is small' in result
        assert 'PROVED Tom chases Jerry' in result

    def test_canonical(self: Self) -> None:
        """Check canonical rendering of English claims."""
        statements = [
            'Every square is a rectangle.',
            'All squares are rectangles.',
            'A square is a kind of rectangle.',
            'If something is a square, then it is a rectangle.',
        ]
        expected = source(statements[0])
        for text in [*statements[1:], ' '.join(statements)]:
            assert source(text) == expected, text

    def test_cli(self: Self) -> None:
        """Exercise passage commands through the CLI."""
        result = invoke_json(dict, 'equivalent', ROOT / 'weak.txt', ROOT / 'strong.txt')
        assert result['result'] == 'IMPLIED_BY'
        s = 'Every square is a rectangle.'
        report = invoke_json(dict, 'understand', '-', '--report', source=s)
        encoded = cli_output('encode', '--advanced', '-', source=s)
        assert encoded.strip() == report['model']
        status, out, error = invoke('equivalent', '-', '-')
        assert (status, out) == (2, '')
        assert 'only one file may be stdin' in error

    def test_context(self: Self) -> None:
        """Preserve the scope of contextual statements."""
        report = compile_passage((ROOT / 'socrates.txt').read_text(encoding='utf8'))
        records = checked_field(report, 'records', list)
        assert [r['status'] for r in records] == [
            'explicit',
            'contextual',
            'explicit',
            'tentative',
            'goal',
        ]
        assert records[1]['referent'] == 'Socrates'
        assert checked_field(report, 'derived', list)[0]['atom'][2] == 'Example.Mortal'
        cli_output('prove', '-', source=checked_field(report, 'model', str))

    @pytest.mark.parametrize(
        ('left', 'right', 'verdict'),
        [
            ('Every A is B.', 'Not every A is B.', 'CONTRADICTORY'),
            ('No A is B.', 'Some B is A.', 'CONTRADICTORY'),
            ('Ada is a student.', 'Ada is not a student.', 'CONTRADICTORY'),
            ('Every A is B.', 'No A is B.', 'INDEPENDENT'),
            ('Every A is B.', 'Some A is B.', 'INDEPENDENT'),
            ('A if B.', 'A only if B.', 'INDEPENDENT'),
            ('A if and only if B.', 'A only if B. B only if A.', 'EQUIVALENT'),
            ('Something is A if it is B.', 'Every B is A.', 'EQUIVALENT'),
            ('x is an even integer.', 'x is divisible by 2.', 'EQUIVALENT'),
            ('x belongs to A.', 'x is an element of A.', 'EQUIVALENT'),
            ('x is greater than y.', 'y is less than x.', 'EQUIVALENT'),
            ('3 divides x.', 'x is divisible by 3.', 'EQUIVALENT'),
            ('x is divisible by 6.', 'x is divisible by 3.', 'IMPLIES'),
        ],
    )
    def test_entailment(
        self: Self,
        left: str,
        right: str,
        verdict: str,
    ) -> None:
        """
        Check quantifier scope, implication direction, and mathematical claims.

        Parameters
        ----------
        left, right, verdict : str
            Ordered passages and their expected logical relationship.
        """
        assert equivalent(left, right)['result'] == verdict

    def test_examples(self: Self) -> None:
        """Compile the advanced English examples."""
        examples = sorted(ROOT.glob('*.model'))
        assert examples
        for path in examples:
            with self.subtests.test(example=path.stem):
                text = path.with_suffix('.txt').read_text(encoding='utf8')
                assert source(text) == path.read_text(encoding='utf8').strip()
                for action in ('roundtrip', 'prove', 'lint'):
                    cli_output(action, path)

    def test_goal_not_premise(self: Self) -> None:
        """Keep goals out of the premises."""
        s = source('Ada is a human. Prove that Ada is mortal.')
        assert 'UNKNOWN goal' in cli_output('prove', '-', source=s, expected=1)
        assert all(atom[2] != 'Example.Mortal' for atom in parse(s)[1])

    def test_implication_order(self: Self) -> None:
        """Preserve the direction of implications."""
        assert source('A if B.') == source('B only if A.')

    def test_lossy_decoding(self: Self) -> None:
        """Reject sources that advanced English cannot reproduce faithfully."""
        fact = source('Ada is a poet.')
        query = '\nqueries:\n  q:\n    select: ?x\n    where: ?x is_a Poet'
        attribute = compile_text('Q is a quadrilateral.\nQ has 4 sides.')
        rules = (EXAMPLES / 'concepts/geometry.model').read_text(encoding='utf8')
        timeline = (EXAMPLES / 'temporal/education.model').read_text(encoding='utf8')
        for model, reason in [
            ('ontology: Legacy', 'expected a typed ontology'),
            (fact + '\naxioms:\n  test: Poet(Ada)', 'unsupported formula'),
            (fact + query, 'unsupported proof request'),
            (attribute, 'unsupported advanced predicate'),
            (rules, 'unsupported advanced rule'),
            (timeline, 'cannot preserve'),
        ]:
            with (
                self.subtests.test(reason=reason),
                pytest.raises(ValueError, match=reason),
            ):
                decode_passage(model)

    def test_questions(self: Self) -> None:
        """Keep questions out of premises and respect relation direction."""
        text = (
            'Jerry is a mouse. Is Jerry small? Tom chases Jerry. Does Jerry chase Tom?'
        )
        model = source(text)
        result = cli_output('prove', '-', source=model, expected=1)
        assert 'UNKNOWN goal Example.Jerry is small' in result
        assert 'UNKNOWN goal Example.Jerry chases Example.Tom' in result
        assert source(decode_passage(model)) == model

    def test_roundtrip(self: Self) -> None:
        """Round-trip controlled statements through MODEL."""
        for sample in [
            'All mice are small. Jerry is a mouse. Is Jerry small?',
            'Tom teaches Jerry. Does Tom teach Jerry?',
            'Tom does not chase Jerry. Does Tom not chase Jerry?',
            'Something is a human if and only if it is a person.',
            'Ada is either a poet or a pilot, but not both.',
            'Ada is not a poet. Ada might be a pilot.',
            'Either A or B. A if B. A and B.',
            'All people are humans. Prove that every person is a human.',
            'Not A. Either A or B, but not both.',
        ]:
            with self.subtests.test(sample=sample):
                model = source(sample)
                assert source(decode_passage(model)) == model

    def test_symbolic_verdicts(self: Self) -> None:
        """Check solver outcomes after controlled-language binding."""
        for text, verdict in (
            ('x is divisible by 4. Prove that x is even.', 'PROVED'),
            ('x is greater than 1. Prove that 1 is greater than x.', 'REFUTED'),
            ('x is divisible by 4. Prove that x is greater than 0.', 'UNKNOWN'),
            (
                'x belongs to A. A is a subset of B. Prove that x belongs to B.',
                'PROVED',
            ),
        ):
            with self.subtests.test(text=text):
                model = source(text)
                assert source(decode_passage(model)) == model
                status = 0 if verdict == 'PROVED' else 1
                output = cli_output('prove', '-', source=model, expected=status)
                assert f'{verdict} theorem Example.goals_1' in output.splitlines()

    def test_tentative(self: Self) -> None:
        """Preserve tentative claims."""
        with Database(':memory:') as db:
            db.load(source('Ada is human. She is probably a poet.'))
            assert db.query('SELECT ?x FROM Example WHERE ?x is_a Poet')['rows'] == []
            exported = db.export('Example', fmt='json')
            assert isinstance(exported, dict)
            assert checked_field(exported, 'ir', dict)['uncertain']

    def test_universal_instantiation(self: Self) -> None:
        """Infer a property of one mouse without asserting it as a fact."""
        model = source(
            'All mice are small. Jerry is a mouse. Is Jerry small?',
        )
        assert ('isa', 'Example.Jerry', 'Example.Small') not in parse(model)[1]
        assert 'PROVED goal Example.Jerry is small' in cli_output(
            'prove',
            '-',
            source=model,
        )

    def test_unknown(self: Self) -> None:
        """Preserve the reason for each inconclusive verdict."""
        for left, right, reason in [
            ('x belongs to A.', 'A is greater than x.', 'incompatible symbol types'),
            ('Ada is a poet.', 'Every Ada is a poet.', 'incompatible symbol types'),
            ('It is red.', 'A.', 'clarification required'),
            ('Ada may be a poet.', 'Ada is a poet.', 'tentative statements'),
            ('A. Not A.', 'B.', 'left is internally inconsistent'),
            ('B.', 'A. Not A.', 'right is internally inconsistent'),
            ('Prove that A.', 'A.', 'goals'),
            ('Unsupported syntax.', 'A.', 'unsupported English statement'),
        ]:
            with self.subtests.test(left=left, right=right):
                report = equivalent(left, right)
                assert report['result'] == 'UNKNOWN'
                assert reason in checked_field(report, 'reason', str)

    def test_version_gate(self: Self) -> None:
        """Enforce the language requirements for advanced statements."""
        model = source('A only if B.')
        with pytest.raises(ValueError, match='unknown section constraints'):
            parse(model.replace('version: 1', compatibility_header(17)))

    def test_xor(self: Self) -> None:
        """Check exclusive disjunction."""
        strong, weak = 'Either A or B, but not both.', 'Either A or B.'
        r = equivalent(strong, weak)
        assert r['result'] == 'IMPLIES'
        checks = checked_field(r, 'checks', dict)
        assert checks['left_without_right']['status'] == 'unsat'
        assert 'True' in checks['right_without_left']['witness']
        assert equivalent(weak, strong)['result'] == 'IMPLIED_BY'


@InvalidInputSuite.cases(
    [
        ('No A is B. Some A is B.', 'inconsistent premises'),
        ('x is greater than y. y is greater than x.', 'inconsistent premises'),
        ('x belongs to A. A is a prime number.', 'conflicting type for A'),
        ('x is divisible by 0.', 'unsupported English statement'),
        ('9 is a prime number.', 'inconsistent premises'),
        ('Does Jerry chases Tom?', 'unsupported English question'),
        ('Tom chases him.', 'name the object explicitly'),
        ('Ada is human', 'end each statement with a period'),
        ('Prove that Ada may be a poet.', 'tentative claims cannot be goals'),
    ],
)
class TestInvalidPassages(InvalidInputSuite):
    """Detect inconsistent statements and unsupported passage syntax."""

    parse_input = staticmethod(compile_passage)


# !SECTION
