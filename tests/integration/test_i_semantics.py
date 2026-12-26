"""
:mod:`tests.integration.test_i_semantics` module.

Test meaning across controlled language inputs.

Notes
-----
Cover disambiguation, inverse relations, and the scope of negation.
"""

import json
from functools import partial
from typing import Self

import pytest

from modellang_core import (
    compile_text,
    dump_ir,
    parse,
    render_text,
    serialize,
    suggest,
    translate,
)
from modellang_core.semantics import compare, review
from tests import EXAMPLES
from tests.support import checked_field
from tests.support.cli import cli_error, cli_output, invoke, invoke_json

# SECTION: CONSTANTS


HERE = EXAMPLES / 'semantics'
encode = partial(compile_text, semantic=True)


# !SECTION


# SECTION: TESTS


class TestSemantic:
    """Exercise meaning across controlled language inputs."""

    def test_bilingual(self: Self) -> None:
        """Compare statements across two languages."""
        for stem in ('scene', 'campus'):
            en = (HERE / f'{stem}.en.txt').read_text(encoding='utf8')
            es = (HERE / f'{stem}.es.txt').read_text(encoding='utf8')
            expected = (HERE / f'{stem}.model').read_text(encoding='utf8').strip()
            assert compare(en, es, 'en', 'es')['equivalent']
            assert encode(en) == encode(es, 'es') == expected
            canonical = dump_ir(parse(expected))
            for src, lang, to in [(en, 'en', 'es'), (es, 'es', 'en')]:
                translated = translate(src, lang, to, semantic=True)
                compiled = encode(translated, to)
                assert compiled == expected
                assert dump_ir(parse(compiled)) == canonical

    def test_commands(self: Self) -> None:
        """Run semantic translation commands."""
        assert invoke_json(list, 'normalize', '-', source='Ada is a pupil.') == [
            ['fact', 'Ada', 'isa', 'Student'],
        ]
        en, es = HERE / 'scene.en.txt', HERE / 'scene.es.txt'
        assert invoke_json(dict, 'compare', en, es, '--to', 'es')['equivalent']
        cli_error('review', '-', '--accept', '1', source='{}')

    def test_context(self: Self) -> None:
        """Use the surrounding discourse to resolve references."""
        assert encode('Ada is a teacher.\nShe is a person.') == encode(
            'Ada is a person.\nAda is an instructor.',
        )
        for text in (
            'She is a student.',
            'Ada is a teacher.\n\nShe is a person.',
            'Ada mentors Bea.\nShe is a person.',
            'Ada is a pupil.\nBea is a student.\nThe student is a person.',
            'Ada might be a student.\nShe is a teacher.',
        ):
            with pytest.raises(ValueError):
                encode(text)

    def test_disambiguation(self: Self) -> None:
        """Disambiguate vocabulary senses."""
        assert encode('Here diamond means rhombus.\nS is a diamond.') == encode(
            'S is a rhombus.',
        )
        for s in [
            'S is a diamond.',
            'Here diamond means circle.\nS is a diamond.',
            'Here diamond means square.',
        ]:
            with pytest.raises(ValueError):
                encode(s)

    def test_disambiguation_scope(self: Self) -> None:
        """Do not carry a sense hint over to the second passage."""
        text = 'S is a diamond.'
        with pytest.raises(ValueError, match='ambiguous class'):
            compare('Here diamond means rhombus.\n' + text, text)

    def test_distinct_names(self: Self) -> None:
        """Preserve explicit inequality in both translation directions."""
        en = 'Alice is distinct from Bob.'
        es = 'Alice es diferente de Bob.'
        assert translate(en, 'en', 'es', semantic=True) == es
        assert translate(es, 'es', 'en', semantic=True) == en

    def test_exception(self: Self) -> None:
        """Interpret exceptions to general statements."""
        rule = 'Every student except Bea is a teacher.'
        for person, premise, verdict, code in [
            ('Bea', 'Not every student is a teacher.', 'DISPROVED', 1),
            ('Ada', 'Ada is distinct from Bea.', 'PROVED', 0),
        ]:
            text = f'{rule}\n{person} is a student.\nIs {person} a teacher?'
            assert 'UNKNOWN goal' in cli_output(
                'prove',
                '-',
                source=encode(text),
                expected=1,
            )
            source = encode(f'{text}\n{premise}')
            output = cli_output('prove', '-', source=source, expected=code)
            assert any(
                line.startswith(f'{verdict} goal Example.{person} ')
                for line in output.splitlines()
            )

    def test_inverses(self: Self) -> None:
        """Normalize inverse relationships."""
        for a, b in [
            ('A precedes B.', 'B follows A.'),
            ('A is inside B.', 'B contains A.'),
            ('A is left of B.', 'B is to the right of A.'),
            ('A is distinct from B.', 'B is different from A.'),
        ]:
            assert encode(a) == encode(b)

    def test_negative_relations(self: Self) -> None:
        """Represent explicitly negative relationships."""
        for s in [
            'Ada does not mentor Bea.',
            'A is not before B.',
            'A is not inside B.',
            'A is not left of B.',
        ]:
            assert encode(s) == encode(translate(s, 'en', 'es', semantic=True), 'es')
        with pytest.raises(ValueError):
            encode('A contains B.\nB is not inside A.')

    def test_pending(self: Self) -> None:
        """Keep unresolved proposals pending."""
        for q in ['might be', 'is probably']:
            src = encode(f'Ada {q} a teacher.\nIs Ada a teacher?')
            assert 'UNKNOWN goal' in cli_output('prove', '-', source=src, expected=1)
            assert 'instances:' not in src
            assert encode(render_text(serialize(parse(src), True))) == src
            cli_error('export', '-', source=src)
            code, _, warning = invoke('export', '-', '--project', source=src)
            assert code == 0
            assert 'Omitted premises: Example.claim_1' in warning
        assert not compare('Ada is a teacher.', 'Ada might be a teacher.')['equivalent']

    def test_quantifiers(self: Self) -> None:
        """Preserve quantifier scope."""
        for a, b in [
            ('Not every pupil is a teacher.', 'Some students are not teachers.'),
            ('There exists a student who is a person.', 'Some people are students.'),
            ('No square is a circle.', 'No circle is a square.'),
        ]:
            assert encode(a) == encode(b)
        assert not compare('Not every pupil is a teacher.', 'No student is a teacher.')[
            'equivalent'
        ]

    def test_review(self: Self) -> None:
        """Review semantic interpretations."""
        data = suggest(
            'Ada is a teacher.\nBea might be a teacher.',
            'en',
            lambda r: {'sentences': r['sentences']},
            semantic=True,
        )
        report = json.dumps(data)
        src = review(report, '2', 'Example')
        assert 'possible Bea' in src
        assert 'Ada' not in src
        for pick in ('0', '3', '2,2', 'all'):
            with pytest.raises(ValueError):
                review(report, pick, 'Example')
        item = checked_field(data, 'items', list)[1]
        item['proposal'] = 'Bea is a teacher.'
        with pytest.raises(ValueError):
            review(json.dumps(data), '2', 'Example')
        item['normalized'] = ['fact', 'Bea', 'isa', 'Teacher']
        with pytest.raises(ValueError):
            review(json.dumps(data), '2', 'Example')

    @pytest.mark.parametrize(
        ('field', 'value', 'reason'),
        [
            ('original', '  ', 'invalid review row'),
            ('original', 'S is a square.\n', 'invalid review row'),
            ('proposal', 'S is a square.\r\n', 'proposal meaning changed'),
            ('original', 'A.\nB.', 'invalid review row'),
            ('proposal', 'A.\nB.', 'proposal meaning changed'),
        ],
    )
    def test_review_sentence_boundaries(
        self: Self,
        field: str,
        value: str,
        reason: str,
    ) -> None:
        """
        Reject edited review rows that lose sentence boundaries.

        Parameters
        ----------
        field : str
            Report field to replace.
        value : str
            Blank or multiline content.
        reason : str
            Expected diagnostic.
        """
        data = suggest('S is a square.', 'en', lambda r: {'sentences': r['sentences']})
        checked_field(data, 'items', list)[0][field] = value
        with pytest.raises(ValueError, match=reason):
            review(json.dumps(data), '1', 'Example')

    def test_suggestion_guard(self: Self) -> None:
        """Validate proposed interpretations before use."""
        for s in [
            'Ada might be a teacher.',
            'Ada could be a teacher.',
            'Ada is probably a teacher.',
            'Ada is not a teacher.',
        ]:
            with pytest.raises(ValueError):
                suggest(
                    s,
                    'en',
                    lambda r: {'sentences': ['Ada is a teacher.']},
                    semantic=True,
                )

    def test_temporal_profile(self: Self) -> None:
        """Reject temporal facts stripped of their strict order axiom."""
        source = encode('A occurs before B.').partition('\naxioms:')[0]
        with pytest.raises(ValueError, match='strict order profile'):
            render_text(source)

    def test_time(self: Self) -> None:
        """Check temporal expressions."""
        out = cli_output('prove', HERE / 'scene.model')
        assert 'temporal_order' in out
        with pytest.raises(ValueError, match='inconsistent'):
            encode('A precedes B.\nB precedes A.')


# !SECTION
