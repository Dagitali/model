"""
:mod:`tests.integration.test_i_advanced` module.

Test controlled English translation and entailment.

Notes
-----
Keep goals separate from premises when checking scope and ambiguity.
"""

from typing import Self

import pytest

from modellang_core import Database, compile_passage, decode_passage, equivalent, parse
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_output, invoke, invoke_json
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = EXAMPLES / 'advanced'


# !SECTION


# SECTION: FIXTURES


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


class TestAdvanced:
    """Exercise controlled English translation and entailment."""

    def test_canonical(self: Self) -> None:
        """Check canonical rendering of English claims."""
        statements = [
            'Every square is a rectangle.',
            'All squares are rectangles.',
            'A square is a kind of rectangle.',
            'If something is a square, then it is a rectangle.',
        ]
        assert len(set(map(source, statements))) == 1
        assert source(' '.join(statements)) == source(statements[0])

    def test_goal_not_premise(self: Self) -> None:
        """Keep goals out of the premises."""
        s = source('Ada is a human. Prove that Ada is mortal.')
        assert 'UNKNOWN goal' in cli_output('prove', '-', source=s, expected=1)
        assert 'Example.Mortal' not in [a[2] for a in parse(s)[1]]

    def test_context(self: Self) -> None:
        """Preserve the scope of contextual statements."""
        report = compile_passage((ROOT / 'socrates.txt').read_text(encoding='utf8'))
        assert [r['status'] for r in report['records']] == [
            'explicit',
            'contextual',
            'explicit',
            'tentative',
            'goal',
        ]
        assert report['records'][1]['referent'] == 'Socrates'
        assert report['derived'][0]['atom'][2] == 'Example.Mortal'
        cli_output('prove', '-', source=checked_field(report, 'model', str))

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

    def test_tentative(self: Self) -> None:
        """Preserve tentative claims."""
        with Database(':memory:') as db:
            db.load(source('Ada is human. She is probably a poet.'))
            assert db.query('SELECT ?x FROM Example WHERE ?x is_a Poet')['rows'] == []
            assert db.export('Example', fmt='json')['ir']['uncertain']

    def test_quantifiers(self: Self) -> None:
        """Verify quantifier scope."""
        for left, right in [
            ('Every A is B.', 'Not every A is B.'),
            ('No A is B.', 'Some B is A.'),
            ('Ada is a student.', 'Ada is not a student.'),
        ]:
            assert equivalent(left, right)['result'] == 'CONTRADICTORY'
        assert equivalent('Every A is B.', 'No A is B.')['result'] == 'INDEPENDENT'
        assert equivalent('Every A is B.', 'Some A is B.')['result'] == 'INDEPENDENT'

    def test_implication_order(self: Self) -> None:
        """Preserve the direction of implications."""
        assert source('A if B.') == source('B only if A.')
        assert equivalent('A if B.', 'A only if B.')['result'] == 'INDEPENDENT'
        for left, right in [
            ('A if and only if B.', 'A only if B. B only if A.'),
            ('Something is A if it is B.', 'Every B is A.'),
        ]:
            assert equivalent(left, right)['result'] == 'EQUIVALENT'

    def test_xor(self: Self) -> None:
        """Check exclusive disjunction."""
        strong, weak = 'Either A or B, but not both.', 'Either A or B.'
        r = equivalent(strong, weak)
        assert r['result'] == 'IMPLIES'
        assert r['checks']['left_without_right']['status'] == 'unsat'
        assert 'True' in r['checks']['right_without_left']['witness']
        assert equivalent(weak, strong)['result'] == 'IMPLIED_BY'

    def test_math(self: Self) -> None:
        """Translate mathematical statements."""
        for a, b in [
            ('x is an even integer.', 'x is divisible by 2.'),
            ('x belongs to A.', 'x is an element of A.'),
            ('x is greater than y.', 'y is less than x.'),
            ('3 divides x.', 'x is divisible by 3.'),
        ]:
            assert equivalent(a, b)['result'] == 'EQUIVALENT'
        assert (
            equivalent('x is divisible by 6.', 'x is divisible by 3.')['result']
            == 'IMPLIES'
        )

    def test_unknown(self: Self) -> None:
        """Preserve an inconclusive verdict."""
        for a, b in [
            ('x belongs to A.', 'A is greater than x.'),
            ('It is red.', 'A.'),
            ('Ada may be a poet.', 'Ada is a poet.'),
            ('A. Not A.', 'B.'),
            ('Prove that A.', 'A.'),
            ('Unsupported syntax.', 'A.'),
        ]:
            result = equivalent(a, b)
            assert result['result'] == 'UNKNOWN'
            assert 'reason' in result

    @pytest.mark.parametrize(
        'sample',
        [
            'No A is B. Some A is B.',
            'x is greater than y. y is greater than x.',
            'x belongs to A. A is a prime number.',
            'x is divisible by 0.',
            '9 is a prime number.',
        ],
    )
    def test_inconsistent(
        self: Self,
        sample: str,
    ) -> None:
        """
        Detect inconsistent statements.

        Parameters
        ----------
        sample : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            source(sample)

    def test_roundtrip(self: Self) -> None:
        """Round-trip controlled statements through MODEL."""
        for sample in [
            'Something is a human if and only if it is a person.',
            'Ada is either a poet or a pilot, but not both.',
            'Ada is not a poet. Ada might be a pilot.',
            'Either A or B. A if B. A and B.',
            'All people are humans. Prove that every person is a human.',
            'Not A. Either A or B, but not both.',
        ]:
            s = source(sample)
            assert source(decode_passage(s)) == s

    def test_examples(self: Self) -> None:
        """Compile the advanced English examples."""
        examples = sorted(ROOT.glob('*.model'))
        assert examples
        for p in examples:
            s = p.read_text(encoding='utf8')
            assert source(p.with_suffix('.txt').read_text(encoding='utf8')) == s.strip()
            for action in ('roundtrip', 'prove', 'lint'):
                cli_output(action, p)

    def test_cli(self: Self) -> None:
        """Exercise passage commands through the CLI."""
        result = invoke_json(dict, 'equivalent', ROOT / 'weak.txt', ROOT / 'strong.txt')
        assert result['result'] == 'IMPLIED_BY'
        s = 'Every square is a rectangle.'
        report = invoke_json(dict, 'understand', '-', '--report', source=s)
        encoded = cli_output('encode', '--advanced', '-', source=s)
        assert encoded.strip() == report['model']

    def test_version_gate(self: Self) -> None:
        """Enforce the language requirements for advanced statements."""
        model = source('A only if B.')
        with pytest.raises(ValueError):
            parse(model.replace('version: 1', compatibility_header(17)))


# !SECTION
