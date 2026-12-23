"""
:mod:`tests.test_semantics` module.

Test meaning across controlled language inputs.

Notes
-----
Cover disambiguation, inverse relations and the scope of negation.
"""

import json
from pathlib import Path
from unittest import TestCase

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
from tests.test_release import invoke

# SECTION: CONSTANTS


HERE = Path('examples/semantics')


# !SECTION


# SECTION: FUNCTIONS


def encode(s, lang='en'):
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


class SemanticTests(TestCase):
    """Exercise meaning across controlled language inputs."""

    def test_bilingual(self):
        """Compare statements across two languages."""
        for stem in ('scene', 'campus'):
            en, es = (
                (HERE / f'{stem}.{lang}.txt').read_text() for lang in ('en', 'es')
            )
            self.assertTrue(compare(en, es, 'en', 'es')['equivalent'])
            self.assertEqual(encode(en), encode(es, 'es'))
            self.assertEqual(encode(en), (HERE / f'{stem}.model').read_text().strip())
            for src, lang, to in [(en, 'en', 'es'), (es, 'es', 'en')]:
                translated = translate(src, lang, to, semantic=True)
                self.assertEqual(encode(translated, to), encode(en))
                self.assertEqual(
                    dump_ir(parse(encode(src, lang))),
                    dump_ir(parse(encode(en))),
                )

    def test_disambiguation(self):
        """Disambiguate vocabulary senses."""
        self.assertEqual(
            encode('Here diamond means rhombus.\nS is a diamond.'),
            encode('S is a rhombus.'),
        )
        for s in [
            'S is a diamond.',
            'Here diamond means circle.\nS is a diamond.',
            'Here diamond means square.',
        ]:
            with self.assertRaises(ValueError):
                encode(s)

    def test_context(self):
        """Use the surrounding discourse to resolve references."""
        self.assertEqual(
            encode('Ada is a teacher.\nShe is a person.'),
            encode('Ada is a person.\nAda is an instructor.'),
        )
        for text in (
            'She is a student.',
            'Ada is a teacher.\n\nShe is a person.',
            'Ada mentors Bea.\nShe is a person.',
            'Ada is a pupil.\nBea is a student.\nThe student is a person.',
            'Ada might be a student.\nShe is a teacher.',
        ):
            with self.assertRaises(ValueError):
                encode(text)

    def test_inverses(self):
        """Normalize inverse relationships."""
        for a, b in [
            ('A precedes B.', 'B follows A.'),
            ('A is inside B.', 'B contains A.'),
            ('A is left of B.', 'B is to the right of A.'),
            ('A is distinct from B.', 'B is different from A.'),
        ]:
            self.assertEqual(encode(a), encode(b))

    def test_quantifiers(self):
        """Preserve quantifier scope."""
        for a, b in [
            ('Not every pupil is a teacher.', 'Some students are not teachers.'),
            ('There exists a student who is a person.', 'Some people are students.'),
            ('No square is a circle.', 'No circle is a square.'),
        ]:
            self.assertEqual(encode(a), encode(b))
        self.assertFalse(
            compare('Not every pupil is a teacher.', 'No student is a teacher.')[
                'equivalent'
            ],
        )

    def test_time(self):
        """Check temporal expressions."""
        code, out, err = invoke('prove', str(HERE / 'scene.model'))
        self.assertEqual(code, 0, err)
        self.assertIn('temporal_order', out)
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            encode('A precedes B.\nB precedes A.')

    def test_negative_relations(self):
        """Represent explicitly negative relationships."""
        for s in [
            'Ada does not mentor Bea.',
            'A is not before B.',
            'A is not inside B.',
            'A is not left of B.',
        ]:
            self.assertEqual(
                encode(s),
                encode(translate(s, 'en', 'es', semantic=True), 'es'),
            )
        with self.assertRaises(ValueError):
            encode('A contains B.\nB is not inside A.')

    def test_exception(self):
        """Interpret exceptions to general statements."""
        src = 'Every student except Bea is a teacher.\nBea is a student.\nIs Bea a teacher?'
        self.assertIn('UNKNOWN', invoke('prove', '-', source=encode(src))[1])
        self.assertIn(
            'DISPROVED',
            invoke(
                'prove',
                '-',
                source=encode(src + '\nNot every student is a teacher.'),
            )[1],
        )
        other = 'Every student except Bea is a teacher.\nAda is a student.\nIs Ada a teacher?'
        self.assertIn('UNKNOWN', invoke('prove', '-', source=encode(other))[1])
        self.assertIn(
            'PROVED',
            invoke('prove', '-', source=encode(other + '\nAda is distinct from Bea.'))[
                1
            ],
        )

    def test_pending(self):
        """Keep unresolved proposals pending."""
        for q in ['might be', 'is probably']:
            src = encode(f'Ada {q} a teacher.\nIs Ada a teacher?')
            self.assertIn('UNKNOWN', invoke('prove', '-', source=src)[1])
            self.assertNotIn('instances:', src)
            self.assertEqual(encode(render_text(serialize(parse(src), True))), src)
            self.assertEqual(invoke('export', '-', source=src)[0], 2)
            self.assertEqual(invoke('export', '-', '--project', source=src)[0], 0)
        self.assertFalse(
            compare('Ada is a teacher.', 'Ada might be a teacher.')['equivalent'],
        )

    def test_review(self):
        """Review semantic interpretations."""
        data = suggest(
            'Ada is a teacher.\nBea might be a teacher.',
            'en',
            lambda r: {'sentences': r['sentences']},
            semantic=True,
        )
        src = review(json.dumps(data), '2', 'Example')
        self.assertIn('possible Bea', src)
        self.assertNotIn('Ada', src)
        for pick in ('0', '3', '2,2', 'all'):
            with self.assertRaises(ValueError):
                review(json.dumps(data), pick, 'Example')
        data['items'][1]['proposal'] = 'Bea is a teacher.'
        with self.assertRaises(ValueError):
            review(json.dumps(data), '2', 'Example')
        data['items'][1]['normalized'] = ['fact', 'Bea', 'isa', 'Teacher']
        with self.assertRaises(ValueError):
            review(json.dumps(data), '2', 'Example')

    def test_suggestion_guard(self):
        """Validate proposed interpretations before use."""
        for s in [
            'Ada might be a teacher.',
            'Ada could be a teacher.',
            'Ada is probably a teacher.',
            'Ada is not a teacher.',
        ]:
            with self.assertRaises(ValueError):
                suggest(
                    s,
                    'en',
                    lambda r: {'sentences': ['Ada is a teacher.']},
                    semantic=True,
                )

    def test_commands(self):
        """Run semantic translation commands."""
        self.assertEqual(
            json.loads(invoke('normalize', '-', source='Ada is a pupil.')[1]),
            [['fact', 'Ada', 'isa', 'Student']],
        )
        code, out, err = invoke(
            'compare',
            str(HERE / 'scene.en.txt'),
            str(HERE / 'scene.es.txt'),
            '--to',
            'es',
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)['equivalent'])
        self.assertEqual(invoke('review', '-', '--accept', '1', source='{}')[0], 2)


# !SECTION
