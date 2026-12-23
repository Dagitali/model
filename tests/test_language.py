"""
:mod:`tests.test_language` module.

Test controlled language translation and rendering.

Notes
-----
Check round trips, Unicode names and ambiguous input.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from modellang_core import (
    compile_text,
    parse,
    render_text,
    serialize,
    suggest,
    translate,
)
from tests.test_release import invoke
from tools.local_chat_adapter import propose

# SECTION: CONSTANTS


HERE = Path('examples/language')
EN = (HERE / 'shapes.en.txt').read_text(encoding='utf8')
ES = (HERE / 'shapes.es.txt').read_text(encoding='utf8')
CAMPUS = HERE / 'campus.model'


# !SECTION


# SECTION: TESTS


class LanguageTests(TestCase):
    """Exercise controlled language translation and rendering."""

    def test_same_program(self):
        """Compare programs compiled from equivalent sentences."""
        en = compile_text(EN, 'en', 'Shapes')
        self.assertEqual(en, compile_text(ES, 'es', 'Shapes'))
        self.assertEqual(en, (HERE / 'shapes.model').read_text(encoding='utf8').strip())

    def test_unicode(self):
        """Preserve Unicode labels."""
        import unicodedata

        self.assertEqual(
            compile_text(ES, 'es'),
            compile_text(
                unicodedata.normalize('NFD', ES),
                'es',
            ),
        )

    def test_aliases_and_order(self):
        """Resolve aliases independently of declaration order."""
        self.assertEqual(
            compile_text('S is a square.\nAll squares are rectangles.\nS is a square.'),
            compile_text('Each square is a rectangle.\nS is a regular quadrilateral.'),
        )

    def test_proved(self):
        """Check a translated proof obligation."""
        code, out, err = invoke('prove', '-', source=compile_text(EN))
        self.assertEqual((code, out.count('PROVED goal'), err), (0, 2, ''))

    def test_round_trip(self):
        """Round-trip typed statements."""
        for text, lang in (
            (EN, 'en'),
            (ES, 'es'),
            ((HERE / 'people.en.txt').read_text(), 'en'),
        ):
            source = compile_text(text, lang)
            for to in ('en', 'es'):
                self.assertEqual(compile_text(render_text(source, to), to), source)
                self.assertEqual(compile_text(translate(text, lang, to), to), source)

    def test_ambiguity(self):
        """Detect ambiguous translations."""
        with self.assertRaisesRegex(ValueError, 'Gemstone.*Rhombus'):
            compile_text('S is a diamond.')
        self.assertIn('rombo', translate('S is a diamond [Rhombus].', 'en', 'es'))
        self.assertIn('gema', translate('S is a diamond [Gemstone].', 'en', 'es'))
        with self.assertRaisesRegex(ValueError, 'not a meaning'):
            compile_text('S is a diamond [Square].')

    def test_rejection(self):
        """Reject unsupported sentences."""
        for text in (
            'It is a square.',
            'S might be a rectangle.',
            'S is a cube.',
            'S is a square. X is a circle.',
            'Every square is not a circle.',
            'S is a square',
            'Ada mentors Bea.',
            'No square has 4 sides.',
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                compile_text(text)

    def test_negative_unknown_and_contradiction(self):
        """Separate negative claims, uncertainty and contradiction."""
        for phrase, expected in [
            ('S is not a square.', 'DISPROVED'),
            ('S is a rectangle.', 'UNKNOWN'),
        ]:
            code, out, _ = invoke(
                'prove',
                '-',
                source=compile_text(phrase + '\nIs S a square?'),
            )
            self.assertEqual(code, 1)
            self.assertIn(expected, out)
        code, out, err = invoke(
            'encode',
            '-',
            '--lang',
            'en',
            source='No square is a circle.\nS is a square.\nS is a circle.',
        )
        self.assertEqual((code, out), (2, ''))
        self.assertIn('inconsistent', err)

    def test_schema_guards(self):
        """Enforce schema constraints during translation."""
        for bad in [
            'Q is a quadrilateral.\nQ has 0 sides.',
            'Q is a quadrilateral.\nQ has 3 sides.\nQ has 4 sides.',
            'Q is a person.\nQ has 4 sides.',
        ]:
            with self.assertRaises(ValueError):
                compile_text(bad)

    def test_lexicon(self):
        """Resolve labels using the selected lexicon."""
        text = (HERE / 'campus.en.txt').read_text()
        output = translate(text, 'en', 'es', CAMPUS)
        self.assertIn('José no es un empleado.', output)
        self.assertEqual(
            compile_text(text, vocab=CAMPUS),
            compile_text(output, 'es', vocab=CAMPUS),
        )
        data = parse(compile_text(text, vocab=CAMPUS))[1].schema
        self.assertEqual(data['vocabulary']['Example.Learner']['fr'], ['étudiant'])

    def test_bad_vocabulary(self):
        """Reject invalid vocabulary entries."""
        src = CAMPUS.read_text(encoding='utf8')
        for a, b in [
            ('pupil', 'STUDENT'),
            ('Learner:', 'Missing:'),
            ('student | learner', 'student | '),
            ('en:', 'En:'),
        ]:
            with self.subTest(b=b), self.assertRaises(ValueError):
                parse(src.replace(a, b))

    def test_dictionary_cannot_add_premises(self):
        """Prevent dictionaries from supplying premises."""
        with TemporaryDirectory() as d:
            p = Path(d) / 'v.model'
            p.write_text(
                CAMPUS.read_text(encoding='utf8') + '\ninstances:\n  Jose: Employee',
                encoding='utf8',
            )
            with self.assertRaisesRegex(ValueError, 'declarations'):
                compile_text('Joseph is a learner.', vocab=p)

    def test_no_loss(self):
        """Guard against lost statements during rendering."""
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            render_text(
                compile_text(EN)
                + '\nqueries:\n  q:\n    select: ?x\n    where: ?x is_a Square',
            )

    def test_table(self):
        """Translate tabular input."""
        flat = compile_text(EN)
        table = compile_text(EN, table=True)
        self.assertEqual(render_text(table), render_text(flat))
        self.assertEqual(serialize(parse(table)), flat)

    def test_cli(self):
        """Run translation commands."""
        code, out, err = invoke(
            'translate',
            '-',
            '--lang',
            'es',
            '--to',
            'en',
            source=ES,
        )
        self.assertEqual((code, err), (0, ''))
        self.assertIn('Every square is a rectangle.', out)
        self.assertEqual(invoke('decode', '-', source=compile_text(ES, 'es'))[1], out)
        code, basic, err = invoke('encode', '-', source='S is a Square.')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('version: 1', basic)
        self.assertIn(('isa', 'S', 'Square'), parse(basic)[1])

    def test_suggestion_is_review_only(self):
        """Require review of proposed translations."""
        report = suggest(
            'S belongs to the set of squares.',
            'en',
            lambda r: {'sentences': ['S is a square.']},
        )
        self.assertEqual(report['status'], 'review_required')
        self.assertEqual(
            report['items'][0]['normalized'],
            ['fact', 'S', 'isa', 'Square'],
        )

    def test_invalid_proposals(self):
        """Reject malformed adapter proposals."""
        for original, proposal in [
            ('S is a square.', 'S is a rectangle.'),
            ('Is S square?', 'S is a square.'),
            ('S is a diamond.', 'S is a rhombus.'),
            ('S is definitely not a square.', 'S is a square.'),
            ('S belongs to class 4.', 'S is a square.'),
            ('Example.', 'S is a square.\nS is a rectangle.'),
            ('Example.', 'ontology: Bad'),
            ('Example.', None),
        ]:
            with self.subTest(original=original), self.assertRaises(ValueError):
                suggest(
                    original,
                    'en',
                    lambda r, proposal=proposal: {'sentences': [proposal]},
                )
        with self.assertRaises(ValueError):
            suggest(
                'A.\nB.',
                'en',
                lambda r: {'sentences': ['S is a square.', 'S is not a square.']},
            )
        for payload in (
            {},
            {'sentences': []},
            {'sentences': ['S is a square.'], 'imports': {}},
        ):
            with self.assertRaises(ValueError):
                suggest('Example.', 'en', lambda r, payload=payload: payload)

    def test_cli_adapter(self):
        """Exercise an adapter through the CLI."""
        with TemporaryDirectory() as d:
            path = Path(d) / 'fixture.py'
            path.write_text(
                'import sys,json\nrequest=json.load(sys.stdin)\nassert "Square" in request["vocabulary"]\nprint(json.dumps({"sentences":["S is a square."]}))',
            )
            c, out, err = invoke(
                'suggest',
                '-',
                '--adapter',
                str(path),
                source='S belongs to the set of squares.',
            )
            self.assertEqual((c, err), (0, ''))
            self.assertEqual(json.loads(out)['status'], 'review_required')

    def test_local_protocol(self):
        """Check the local adapter protocol."""
        with (
            patch.dict(
                'os.environ',
                {
                    'MODEL_LOCAL_LLM': 'fixture',
                    'MODEL_LOCAL_PORT': '8080',
                },
            ),
            patch('tools.local_chat_adapter.http.client.HTTPConnection') as connection,
        ):
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(
                {
                    'choices': [
                        {
                            'message': {
                                'content': json.dumps(
                                    {'sentences': ['S is a square.']},
                                ),
                            },
                        },
                    ],
                },
            )
            report = suggest('S belongs to the set of squares.', 'en', propose)
            self.assertEqual(report['status'], 'review_required')
            connection.assert_called_once_with('127.0.0.1', 8080, timeout=45)

    def test_existential_is_not_universal(self):
        """Distinguish existential claims from universal ones."""
        src = 'Some squares are rectangles.\nIs every square a rectangle?'
        doc = compile_text(src)
        self.assertEqual(compile_text(translate(src, 'en', 'es'), 'es'), doc)
        code, out, _ = invoke('prove', '-', source=doc)
        self.assertEqual(code, 1)
        self.assertIn('UNKNOWN theorem', out)

    def test_universal_question(self):
        """Translate a universal question."""
        doc = compile_text(
            'All squares are rectangles.\nEvery rectangle is a quadrilateral.\nIs every square a quadrilateral?',
        )
        code, out, _ = invoke('prove', '-', source=doc)
        self.assertEqual(code, 0)
        self.assertIn('PROVED theorem', out)

    def test_inconsistent_quantifiers(self):
        """Detect inconsistent quantifiers."""
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            compile_text('No student is a teacher.\nSome students are teachers.')

    def test_negative_theorem_never_becomes_premise(self):
        """Keep negative theorems out of the premises."""
        source = compile_text('S is not a square.').replace('axioms:', 'theorems:')
        with self.assertRaisesRegex(ValueError, 'unsupported formula'):
            render_text(source)


# !SECTION
