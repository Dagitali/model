"""
:mod:`tests.integration.test_i_language` module.

Test controlled language translation and rendering.

Notes
-----
Check round trips, Unicode names and ambiguous input.
"""

import json
import unicodedata
from collections.abc import Mapping
from typing import Self
from unittest.mock import Mock, patch

import pytest

from modellang_core import (
    compile_text,
    parse,
    render_text,
    serialize,
    suggest,
    translate,
)
from tests import EXAMPLES
from tests.support.cli import cli_output, invoke, invoke_json
from tests.support.subtests import SubtestSuite
from tests.support.workspace import WorkspaceSuite
from tools.local_chat_adapter import propose

# SECTION: CONSTANTS


HERE = EXAMPLES / 'language'
PROPOSAL = 'S belongs to the set of squares.'
EN = (HERE / 'shapes.en.txt').read_text(encoding='utf8')
ES = (HERE / 'shapes.es.txt').read_text(encoding='utf8')
CAMPUS = HERE / 'campus.model'


# !SECTION


# SECTION: TESTS


class TestLanguage(SubtestSuite):
    """Exercise controlled language translation and rendering."""

    def test_same_program(self: Self) -> None:
        """Compare programs compiled from equivalent sentences."""
        en = compile_text(EN, 'en', 'Shapes')
        assert en == compile_text(ES, 'es', 'Shapes')
        assert en == (HERE / 'shapes.model').read_text(encoding='utf8').strip()

    def test_unicode(self: Self) -> None:
        """Preserve Unicode labels."""
        decomposed = unicodedata.normalize('NFD', ES)
        assert compile_text(ES, 'es') == compile_text(decomposed, 'es')

    def test_aliases_and_order(self: Self) -> None:
        """Resolve aliases independently of declaration order."""
        assert compile_text(
            'S is a square.\nAll squares are rectangles.\nS is a square.',
        ) == compile_text('Each square is a rectangle.\nS is a regular quadrilateral.')

    def test_proved(self: Self) -> None:
        """Check a translated proof obligation."""
        output = cli_output('prove', '-', source=compile_text(EN))
        assert output.count('PROVED goal') == 2

    def test_round_trip(self: Self) -> None:
        """Round-trip typed statements."""
        for text, lang in (
            (EN, 'en'),
            (ES, 'es'),
            ((HERE / 'people.en.txt').read_text(encoding='utf8'), 'en'),
        ):
            source = compile_text(text, lang)
            for to in ('en', 'es'):
                assert compile_text(render_text(source, to), to) == source
                assert compile_text(translate(text, lang, to), to) == source

    def test_ambiguity(self: Self) -> None:
        """Detect ambiguous translations."""
        with pytest.raises(ValueError, match='Gemstone.*Rhombus'):
            compile_text('S is a diamond.')
        assert 'rombo' in translate('S is a diamond [Rhombus].', 'en', 'es')
        assert 'gema' in translate('S is a diamond [Gemstone].', 'en', 'es')
        with pytest.raises(ValueError, match='not a meaning'):
            compile_text('S is a diamond [Square].')

    @pytest.mark.parametrize(
        'text',
        (
            'It is a square.',
            'S might be a rectangle.',
            'S is a cube.',
            'S is a square. X is a circle.',
            'Every square is not a circle.',
            'S is a square',
            'Ada mentors Bea.',
            'No square has 4 sides.',
            'Q is a quadrilateral.\nQ has 0 sides.',
            'Q is a quadrilateral.\nQ has 3 sides.\nQ has 4 sides.',
            'Q is a person.\nQ has 4 sides.',
        ),
    )
    def test_rejection(
        self: Self,
        text: str,
    ) -> None:
        """
        Reject unsupported sentences and violations of schema constraints.

        Parameters
        ----------
        text : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            compile_text(text)

    def test_negative_unknown_and_contradiction(self: Self) -> None:
        """Separate negative claims, uncertainty and contradiction."""
        for phrase, expected in [
            ('S is not a square.', 'DISPROVED'),
            ('S is a rectangle.', 'UNKNOWN'),
        ]:
            source = compile_text(phrase + '\nIs S a square?')
            assert expected in cli_output('prove', '-', source=source, expected=1)
        source = 'No square is a circle.\nS is a square.\nS is a circle.'
        code, out, err = invoke('encode', '-', '--lang', 'en', source=source)
        assert (code, out) == (2, '')
        assert 'inconsistent' in err

    def test_lexicon(self: Self) -> None:
        """Resolve labels using the selected lexicon."""
        text = (HERE / 'campus.en.txt').read_text(encoding='utf8')
        output = translate(text, 'en', 'es', CAMPUS)
        assert 'José no es un empleado.' in output
        source = compile_text(text, vocab=CAMPUS)
        assert source == compile_text(output, 'es', vocab=CAMPUS)
        data = parse(source)[1].schema
        assert data['vocabulary']['Example.Learner']['fr'] == ['étudiant']

    def test_bad_vocabulary(self: Self) -> None:
        """Reject invalid vocabulary entries."""
        src = CAMPUS.read_text(encoding='utf8')
        for a, b in [
            ('pupil', 'STUDENT'),
            ('Learner:', 'Missing:'),
            ('student | learner', 'student | '),
            ('en:', 'En:'),
        ]:
            with self.subtests.test(b=b), pytest.raises(ValueError):
                parse(src.replace(a, b))

    def test_no_loss(self: Self) -> None:
        """Guard against lost statements during rendering."""
        query = '\nqueries:\n  q:\n    select: ?x\n    where: ?x is_a Square'
        with pytest.raises(ValueError, match='exceeds'):
            render_text(compile_text(EN) + query)

    def test_table(self: Self) -> None:
        """Translate tabular input."""
        flat = compile_text(EN)
        table = compile_text(EN, table=True)
        assert render_text(table) == render_text(flat)
        assert serialize(parse(table)) == flat

    def test_cli(self: Self) -> None:
        """Run translation commands."""
        out = cli_output('translate', '-', '--lang', 'es', '--to', 'en', source=ES)
        assert 'Every square is a rectangle.' in out
        assert cli_output('decode', '-', source=compile_text(ES, 'es')) == out
        basic = cli_output('encode', '-', source='S is a Square.')
        assert 'version: 1' in basic
        assert ('isa', 'S', 'Square') in parse(basic)[1]

    def test_suggestion_is_review_only(self: Self) -> None:
        """Require review of proposed translations."""
        report = suggest(
            PROPOSAL,
            'en',
            lambda r: {'sentences': ['S is a square.']},
        )
        assert report['status'] == 'review_required'
        assert report['items'][0]['normalized'] == ['fact', 'S', 'isa', 'Square']

    def test_invalid_proposals(self: Self) -> None:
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
            adapter = Mock(return_value={'sentences': [proposal]})
            with self.subtests.test(proposal=proposal), pytest.raises(ValueError):
                suggest(original, 'en', adapter)
        with pytest.raises(ValueError):
            suggest(
                'A.\nB.',
                'en',
                lambda r: {'sentences': ['S is a square.', 'S is not a square.']},
            )
        payload: Mapping[str, object]
        for payload in (
            {},
            {'sentences': []},
            {'sentences': ['S is a square.'], 'imports': {}},
        ):
            with pytest.raises(ValueError):
                suggest('Example.', 'en', Mock(return_value=payload))

    def test_local_protocol(self: Self) -> None:
        """Check the local adapter protocol."""
        with (
            patch.dict(
                'os.environ',
                MODEL_LOCAL_LLM='fixture',
                MODEL_LOCAL_PORT='8080',
            ),
            patch('tools.local_chat_adapter.http.client.HTTPConnection') as connection,
        ):
            client = connection.return_value
            response = client.getresponse.return_value
            response.status = 200
            content = json.dumps({'sentences': ['S is a square.']})
            response.read.return_value = json.dumps(
                {'choices': [{'message': {'content': content}}]},
            ).encode()
            assert suggest(PROPOSAL, 'en', propose)['status'] == 'review_required'
            connection.assert_called_once_with('127.0.0.1', 8080, timeout=45)
            client.close.assert_called_once()
            client.reset_mock()
            response.status = 503
            with pytest.raises(ValueError, match='unexpected server response 503'):
                suggest(PROPOSAL, 'en', propose)
            client.close.assert_called_once()

    def test_existential_is_not_universal(self: Self) -> None:
        """Distinguish existential claims from universal ones."""
        src = 'Some squares are rectangles.\nIs every square a rectangle?'
        doc = compile_text(src)
        assert compile_text(translate(src, 'en', 'es'), 'es') == doc
        assert 'UNKNOWN theorem' in cli_output('prove', '-', source=doc, expected=1)

    def test_universal_question(self: Self) -> None:
        """Translate a universal question."""
        doc = compile_text(
            'All squares are rectangles.\nEvery rectangle is a quadrilateral.\nIs every square a quadrilateral?',
        )
        assert 'PROVED theorem' in cli_output('prove', '-', source=doc)

    def test_inconsistent_quantifiers(self: Self) -> None:
        """Detect inconsistent quantifiers."""
        with pytest.raises(ValueError, match='inconsistent'):
            compile_text('No student is a teacher.\nSome students are teachers.')

    def test_negative_theorem_never_becomes_premise(self: Self) -> None:
        """Keep negative theorems out of the premises."""
        source = compile_text('S is not a square.').replace('axioms:', 'theorems:')
        with pytest.raises(ValueError, match='unsupported formula'):
            render_text(source)


class TestLanguageFiles(WorkspaceSuite):
    """Exercise dictionaries and adapters in isolated workspaces."""

    def test_dictionary_cannot_add_premises(self: Self) -> None:
        """Prevent dictionaries from supplying premises."""
        p = self.root / 'v.model'
        p.write_text(
            CAMPUS.read_text(encoding='utf8') + '\ninstances:\n  Jose: Employee',
            encoding='utf8',
        )
        with pytest.raises(ValueError, match='declarations'):
            compile_text('Joseph is a learner.', vocab=p)

    def test_cli_adapter(self: Self) -> None:
        """Exercise an adapter through the CLI."""
        path = self.root / 'fixture.py'
        path.write_text(
            'import sys,json\nrequest=json.load(sys.stdin)\nassert "Square" in request["vocabulary"]\nprint(json.dumps({"sentences":["S is a square."]}))',
        )
        result = invoke_json(dict, 'suggest', '-', '--adapter', path, source=PROPOSAL)
        assert result['status'] == 'review_required'


# !SECTION
