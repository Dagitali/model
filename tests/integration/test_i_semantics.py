"""
:mod:`tests.integration.test_i_semantics` module.

Test meaning across controlled language inputs.

Notes
-----
Cover disambiguation, inverse relations and the scope of negation.
"""

import json
from pathlib import Path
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
from tests.support.cli import cli_error, cli_output, invoke, invoke_json

# SECTION: CONSTANTS


HERE = Path('examples/semantics')


# !SECTION


# SECTION: FUNCTIONS


def encode(
    s: str,
    lang: str = 'en',
) -> str:
    """
    Compile controlled text with semantic analysis enabled.

    Parameters
    ----------
    s : str
        Source text to interpret.
    lang : str, optional
        Language code for the selected vocabulary.

    Returns
    -------
    str
        Generated MODEL source.
    """
    return compile_text(s, lang, semantic=True)


# !SECTION


# SECTION: TESTS


class TestSemantic:
    """Exercise meaning across controlled language inputs."""

    def test_bilingual(self: Self) -> None:
        """Compare statements across two languages."""
        for stem in ('scene', 'campus'):
            en, es = (
                (HERE / f'{stem}.{lang}.txt').read_text() for lang in ('en', 'es')
            )
            assert compare(en, es, 'en', 'es')['equivalent']
            assert encode(en) == encode(es, 'es')
            assert encode(en) == (HERE / f'{stem}.model').read_text().strip()
            for src, lang, to in [(en, 'en', 'es'), (es, 'es', 'en')]:
                translated = translate(src, lang, to, semantic=True)
                assert encode(translated, to) == encode(en)
                assert dump_ir(parse(encode(src, lang))) == dump_ir(parse(encode(en)))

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

    def test_inverses(self: Self) -> None:
        """Normalize inverse relationships."""
        for a, b in [
            ('A precedes B.', 'B follows A.'),
            ('A is inside B.', 'B contains A.'),
            ('A is left of B.', 'B is to the right of A.'),
            ('A is distinct from B.', 'B is different from A.'),
        ]:
            assert encode(a) == encode(b)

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

    def test_time(self: Self) -> None:
        """Check temporal expressions."""
        out = cli_output('prove', HERE / 'scene.model')
        assert 'temporal_order' in out
        with pytest.raises(ValueError, match='inconsistent'):
            encode('A precedes B.\nB precedes A.')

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

    def test_exception(self: Self) -> None:
        """Interpret exceptions to general statements."""
        src = 'Every student except Bea is a teacher.\nBea is a student.\nIs Bea a teacher?'
        assert 'UNKNOWN' in invoke('prove', '-', source=encode(src))[1]
        assert (
            'DISPROVED'
            in invoke(
                'prove',
                '-',
                source=encode(src + '\nNot every student is a teacher.'),
            )[1]
        )
        other = 'Every student except Bea is a teacher.\nAda is a student.\nIs Ada a teacher?'
        assert 'UNKNOWN' in invoke('prove', '-', source=encode(other))[1]
        assert (
            'PROVED'
            in invoke(
                'prove',
                '-',
                source=encode(other + '\nAda is distinct from Bea.'),
            )[1]
        )

    def test_pending(self: Self) -> None:
        """Keep unresolved proposals pending."""
        for q in ['might be', 'is probably']:
            src = encode(f'Ada {q} a teacher.\nIs Ada a teacher?')
            assert 'UNKNOWN' in invoke('prove', '-', source=src)[1]
            assert 'instances:' not in src
            assert encode(render_text(serialize(parse(src), True))) == src
            cli_error('export', '-', source=src)
            code, _, warning = invoke('export', '-', '--project', source=src)
            assert code == 0
            assert 'Omitted premises: Example.claim_1' in warning
        assert not compare('Ada is a teacher.', 'Ada might be a teacher.')['equivalent']

    def test_review(self: Self) -> None:
        """Review semantic interpretations."""
        data = suggest(
            'Ada is a teacher.\nBea might be a teacher.',
            'en',
            lambda r: {'sentences': r['sentences']},
            semantic=True,
        )
        src = review(json.dumps(data), '2', 'Example')
        assert 'possible Bea' in src
        assert 'Ada' not in src
        for pick in ('0', '3', '2,2', 'all'):
            with pytest.raises(ValueError):
                review(json.dumps(data), pick, 'Example')
        data['items'][1]['proposal'] = 'Bea is a teacher.'
        with pytest.raises(ValueError):
            review(json.dumps(data), '2', 'Example')
        data['items'][1]['normalized'] = ['fact', 'Bea', 'isa', 'Teacher']
        with pytest.raises(ValueError):
            review(json.dumps(data), '2', 'Example')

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

    def test_commands(self: Self) -> None:
        """Run semantic translation commands."""
        assert invoke_json(list, 'normalize', '-', source='Ada is a pupil.') == [
            ['fact', 'Ada', 'isa', 'Student'],
        ]
        result = invoke_json(
            dict,
            'compare',
            HERE / 'scene.en.txt',
            HERE / 'scene.es.txt',
            '--to',
            'es',
        )
        assert result['equivalent']
        cli_error('review', '-', '--accept', '1', source='{}')


# !SECTION
