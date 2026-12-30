"""
:mod:`tests.integration.natural_language.test_i_translation` module.

Test controlled language translation and rendering.

Notes
-----
Check round trips, Unicode names, and ambiguous input.
"""

import json
import subprocess
import unicodedata
from pathlib import Path
from typing import Self
from unittest.mock import Mock, patch

import pytest

from modellang_core import (
    compile_text,
    dump_ir,
    parse,
    render_text,
    serialize,
    suggest,
    translate,
    v1,
)
from modellang_core.natural_language.lexicon import dictionary
from tests import EXAMPLES
from tests.support import InvalidInputSuite
from tests.support.cli import cli_error, cli_output, invoke, invoke_json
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

    def test_adapter_contract(self: Self) -> None:
        """Require one consistent proposal per nonempty input line."""
        provider = Mock()
        with pytest.raises(ValueError, match='no sentences'):
            suggest('  \n', 'en', provider)
        provider.assert_not_called()
        payload: object
        extra = {'sentences': ['S is a square.'], 'imports': {}}
        for payload in ({}, {'sentences': []}, extra):
            with (
                self.subtests.test(payload=payload),
                pytest.raises(ValueError, match='exactly one'),
            ):
                suggest('Example.', 'en', Mock(return_value=payload))
        provider.return_value = {'sentences': ['S is a square.', 'S is not a square.']}
        with pytest.raises(ValueError, match='inconsistent premises'):
            suggest('A.\nB.', 'en', provider)

    def test_adapter_mutation(self: Self) -> None:
        """Reject a provider that overwrites its copy of the original."""

        def overwrite(request: dict[str, object]) -> dict[str, object]:
            """
            Return an in-place change of meaning.

            Parameters
            ----------
            request : dict
                Provider input with a mutable sentence list.

            Returns
            -------
            dict
                Proposal reusing that same list.
            """
            sentences = request['sentences']
            assert isinstance(sentences, list)
            sentences[0] = 'S is a rectangle.'
            return {'sentences': sentences}

        with pytest.raises(ValueError, match='changed an already understood'):
            suggest('S is a square.', 'en', overwrite)

    def test_adjectives(self: Self) -> None:
        """Render the irregular plural and adjective through the dictionary."""
        text = 'All mice are small.\nJerry is a mouse.\nIs Jerry small?'
        model = compile_text(text)
        english = render_text(model, 'en')
        assert 'Every mouse is small.' in english
        assert 'Is Jerry small?' in english
        assert compile_text(english) == model
        assert 'PROVED' in cli_output('prove', '-', source=model)

    def test_aliases_and_order(self: Self) -> None:
        """Resolve aliases independently of declaration order."""
        assert compile_text(
            'S is a square.\nAll squares are rectangles.\nS is a square.',
        ) == compile_text('Each square is a rectangle.\nS is a regular quadrilateral.')

    def test_ambiguity(self: Self) -> None:
        """Detect ambiguous translations."""
        with pytest.raises(ValueError, match='Gemstone.*Rhombus'):
            compile_text('S is a diamond.')
        assert 'rombo' in translate('S is a diamond [Rhombus].', 'en', 'es')
        assert 'gema' in translate('S is a diamond [Gemstone].', 'en', 'es')
        with pytest.raises(ValueError, match='not a meaning'):
            compile_text('S is a diamond [Square].')

    def test_bad_vocabulary(self: Self) -> None:
        """Reject invalid vocabulary entries."""
        src = CAMPUS.read_text(encoding='utf8')
        for old, new, reason in [
            ('pupil', 'STUDENT', 'duplicate synonym'),
            ('Learner:', 'Missing:', 'undeclared vocabulary symbol'),
            ('student | learner', 'student | ', 'empty label'),
            ('en:', 'En:', 'lowercase language code'),
        ]:
            with self.subtests.test(label=new), pytest.raises(ValueError, match=reason):
                parse(src.replace(old, new))

    def test_cli(self: Self) -> None:
        """Run translation commands."""
        out = cli_output('translate', '-', '--lang', 'es', '--to', 'en', source=ES)
        assert 'Every square is a rectangle.' in out
        assert cli_output('decode', '-', source=compile_text(ES, 'es')) == out
        basic = cli_output('encode', '-', source='S is a Square.')
        assert 'version: 1' in basic
        assert ('isa', 'S', 'Square') in parse(basic)[1]

    @pytest.mark.parametrize(
        ('signature', 'incompatible'),
        [('[Natural]', False), ('[Boolean]', True), ('[Natural, Natural]', True)],
    )
    def test_dictionary_conflict(
        self: Self,
        tmp_path: Path,
        signature: str,
        incompatible: bool,
    ) -> None:
        """
        Report both imported URI bindings and distinguish signature changes.

        Parameters
        ----------
        tmp_path : Path
            Isolated importing workspace.
        signature : str
            Argument types in the second dictionary.
        incompatible : bool
            Whether the signatures differ.
        """
        first, second = tmp_path / 'a.model', tmp_path / 'b.model'
        entry = tmp_path / 'entry.model'
        entry.write_text(
            'ontology: Entry\nversion: 1\nimports:\n  a: a.model\n  b: b.model\n',
            encoding='utf8',
        )
        first.write_text(
            'ontology: A\nversion: 1\npredicates:\n  P: [Natural]\n'
            'vocabulary:\n  P:\n    en: present\n',
            encoding='utf8',
        )
        source = (
            f'ontology: B\nversion: 1\npredicates:\n  P: {signature}\n'
            'vocabulary:\n  P:\n    en: present\n'
        )
        second.write_text(source, encoding='utf8')
        assert v1.check(file=entry)['valid']
        second.write_text(source + 'uris:\n  P: urn:model:A:P\n', encoding='utf8')
        with pytest.raises(v1.SDKError, match='duplicate URI urn:model:A:P') as failure:
            v1.check(file=entry)
        exc = failure.value
        assert exc.code == 'MODEL_ERROR'
        assert exc.details['path'] == str(second.resolve())
        assert exc.details['line'] == 9
        assert f'A.P at {first.resolve()}:4' in str(exc)
        assert f'B.P at {second.resolve()}:9' in str(exc)
        assert ('incompatible signatures' in str(exc)) is incompatible

    def test_dictionary_identity(self: Self) -> None:
        """Preserve term IDs, sources, and argument order on round trips."""
        path = HERE / 'mice.model'
        lex = dictionary(path, 'en')
        for word in ('mouse', 'house mouse', 'MICE'):
            assert lex.resolve(word, 'class') == 'Mouse'
        assert lex.label('Mouse', 'class') == 'mouse'
        assert lex.resolve('chases', 'formula predicate') == 'Chases'
        source = path.read_text(encoding='utf8')
        program = parse(source)
        data = json.loads(dump_ir(program))
        assert dump_ir(parse(serialize(program))) == dump_ir(program)
        assert data['term_metadata']['Animals.Mouse'] == {
            'source': 'MODEL animal vocabulary, entry 001',
            'inflections': {'en': {'plural': 'mice'}},
        }
        assert data['predicate_types']['Animals.Chases'] == [
            'Animals.Cat',
            'Animals.Mouse',
        ]
        assert data['uris']['Animals.Chases'] == 'urn:example:animals:Chases'
        renamed = source.replace('label: mouse', 'label: field mouse')
        assert json.loads(dump_ir(parse(renamed)))['uris'] == data['uris']
        assert data['uris']['Animals.Mouse'] == 'urn:example:animals:001'
        assert not any(data[key] for key in ('facts', 'rules', 'formulas'))

    @pytest.mark.parametrize(
        ('premise', 'expected'),
        [('', 'UNKNOWN'), ('All mice are small.\n', 'PROVED')],
    )
    def test_dictionary_premises(
        self: Self,
        premise: str,
        expected: str,
    ) -> None:
        """
        Require a stated rule before inferring that Jerry is small.

        Parameters
        ----------
        premise : str
            Optional universal assertion supplied by the speaker.
        expected : str
            Ground query result after compiling the passage.
        """
        passage = premise + 'Jerry is a mouse.\nIs Jerry small?'
        path = HERE / 'mice.model'
        source = cli_output(
            'encode',
            '-',
            '--lang',
            'en',
            '--vocab',
            str(path),
            source=passage,
        )
        assert source == compile_text(passage, vocab=path) + '\n'
        assert v1.ask('Jerry is_a Small', source=source)['status'] == expected

    @pytest.mark.parametrize('semantic', [False, True])
    def test_dictionary_snapshot(
        self: Self,
        semantic: bool,
    ) -> None:
        """
        Resolve both languages against the same vocabulary file contents.

        Parameters
        ----------
        semantic : bool
            Whether discourse resolution is enabled.
        """
        with patch(
            'modellang_core.natural_language.translation.dictionary',
            wraps=dictionary,
        ) as load:
            assert translate('S is a square.', 'en', 'es', semantic=semantic)
        load.assert_called_once_with(None, 'en')

    def test_existential_is_not_universal(self: Self) -> None:
        """Distinguish existential claims from universal ones."""
        src = 'Some squares are rectangles.\nIs every square a rectangle?'
        doc = compile_text(src)
        assert compile_text(translate(src, 'en', 'es'), 'es') == doc
        assert 'UNKNOWN theorem' in cli_output('prove', '-', source=doc, expected=1)

    def test_inconsistent_quantifiers(self: Self) -> None:
        """Detect inconsistent quantifiers."""
        with pytest.raises(ValueError, match='inconsistent'):
            compile_text('No student is a teacher.\nSome students are teachers.')

    def test_invalid_name(self: Self) -> None:
        """Keep invalid ontology names out of generated source."""
        with pytest.raises(ValueError, match='invalid ontology name'):
            compile_text('S is a square.', name='two words')

    def test_invalid_proposals(self: Self) -> None:
        """Reject altered meanings and malformed adapter proposals."""
        square = 'S is a square.'
        for original, proposal, reason in [
            (square, 'S is a rectangle.', 'already understood'),
            ('Is S square?', square, 'already understood'),
            ('S is a diamond.', 'S is a rhombus.', 'ambiguous class'),
            ('S is definitely not a square.', square, 'lost explicit negation'),
            ('Could S be square?', square, 'lost explicit uncertainty'),
            ('Everyone except S.', square, 'lost explicit exception'),
            ('Is this square?', square, 'changed question status'),
            ('S belongs to class 4.', square, 'numeric literals'),
            ('Example.', square + '\nS is a rectangle.', 'multiline proposal'),
            ('Example.', square + '\n', 'multiline proposal'),
            ('Example.', square + '\r\n', 'multiline proposal'),
            ('Example.', square + '\u2028', 'multiline proposal'),
            ('Example.', 'ontology: Bad', 'one statement'),
            ('Example.', None, 'missing or multiline'),
        ]:
            adapter = Mock(return_value={'sentences': [proposal]})
            with self.subtests.test(original=original, proposal=proposal):
                with pytest.raises(ValueError, match=f'line 1: .*{reason}'):
                    suggest(original, 'en', adapter)

    def test_lexicon(self: Self) -> None:
        """Resolve labels using the selected lexicon."""
        text = (HERE / 'campus.en.txt').read_text(encoding='utf8')
        output = translate(text, 'en', 'es', CAMPUS)
        assert 'José no es un empleado.' in output
        source = compile_text(text, vocab=CAMPUS)
        assert source == compile_text(output, 'es', vocab=CAMPUS)
        facts = parse(source)[1]
        assert hasattr(facts, 'schema')
        assert facts.schema['vocabulary']['Example.Learner']['fr'] == ['étudiant']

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

    def test_negative_theorem_never_becomes_premise(self: Self) -> None:
        """Keep negative theorems out of the premises."""
        source = compile_text('S is not a square.').replace('axioms:', 'theorems:')
        with pytest.raises(ValueError, match='unsupported formula'):
            render_text(source)

    def test_negative_unknown_and_contradiction(self: Self) -> None:
        """Separate negative claims, uncertainty, and contradiction."""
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

    def test_no_loss(self: Self) -> None:
        """Guard against lost statements during rendering."""
        query = '\nqueries:\n  q:\n    select: ?x\n    where: ?x is_a Square'
        with pytest.raises(ValueError, match='exceeds'):
            render_text(compile_text(EN) + query)

    def test_proved(self: Self) -> None:
        """Check a translated proof obligation."""
        output = cli_output('prove', '-', source=compile_text(EN))
        assert output.count('PROVED goal') == 2

    @pytest.mark.parametrize(
        ('source', 'reason'),
        [
            (
                'ontology: Bare\nclasses:\n  - Square',
                'expected an ontology with vocabulary',
            ),
            ('ontology: Empty\nversion: 1', 'no translatable statements'),
            (
                'ontology: Nested\nversion: 1\nclasses:\n  - Square\nrules:\n'
                '  both: ?x is_a Square ∧ ?x is_a Square ⇒ ?x is_a Square',
                'unsupported translation rule both',
            ),
        ],
    )
    def test_render_rejection(
        self: Self,
        source: str,
        reason: str,
    ) -> None:
        """
        Reject inputs that cannot be rendered as controlled sentences.

        Parameters
        ----------
        source : str
            Ontology outside the translation subset.
        reason : str
            Expected explanation.
        """
        with pytest.raises(ValueError, match=reason):
            render_text(source)

    def test_round_trip(self: Self) -> None:
        """Round-trip typed statements."""
        for text, lang in (
            (EN, 'en'),
            (ES, 'es'),
            ((HERE / 'people.en.txt').read_text(encoding='utf8'), 'en'),
        ):
            source = compile_text(text, lang)
            for to in ('en', 'es'):
                with self.subtests.test(source=text.splitlines()[0], target=to):
                    assert compile_text(render_text(source, to), to) == source
                    assert compile_text(translate(text, lang, to), to) == source

    def test_same_program(self: Self) -> None:
        """Compare programs compiled from equivalent sentences."""
        en = compile_text(EN, 'en', 'Shapes')
        assert en == compile_text(ES, 'es', 'Shapes')
        assert en == (HERE / 'shapes.model').read_text(encoding='utf8').strip()

    def test_suggestion_is_review_only(self: Self) -> None:
        """Require review of proposed translations."""
        provider = Mock(return_value={'sentences': ['S is a square.']})
        report = suggest(PROPOSAL, 'en', provider)
        provider.assert_called_once()
        assert provider.call_args.args[0]['sentences'] == [PROPOSAL]
        assert report['status'] == 'review_required'
        items = report['items']
        assert isinstance(items, list) and len(items) == 1
        assert items[0]['normalized'] == ['fact', 'S', 'isa', 'Square']

    def test_table(self: Self) -> None:
        """Translate tabular input."""
        flat = compile_text(EN)
        table = compile_text(EN, table=True)
        assert render_text(table) == render_text(flat)
        assert serialize(parse(table)) == flat

    def test_unicode(self: Self) -> None:
        """Preserve Unicode labels."""
        decomposed = unicodedata.normalize('NFD', ES)
        assert compile_text(ES, 'es') == compile_text(decomposed, 'es')

    def test_universal_question(self: Self) -> None:
        """Translate a universal question."""
        doc = compile_text(
            'All squares are rectangles.\nEvery rectangle is a quadrilateral.\nIs every square a quadrilateral?',
        )
        assert 'PROVED theorem' in cli_output('prove', '-', source=doc)


class TestLanguageFiles(WorkspaceSuite):
    """Exercise dictionaries and adapters in isolated workspaces."""

    def test_adapter_errors(self: Self) -> None:
        """Reject directories and report process failures without proposals."""
        suggest_cli = ('suggest', '-', '--adapter')
        assert 'trusted adapter file' in cli_error(
            *suggest_cli,
            self.root,
            source=PROPOSAL,
        )
        adapter = self.root / 'adapter'
        adapter.touch()
        failures = [
            subprocess.TimeoutExpired('adapter', 60),
            subprocess.CompletedProcess([], 7),
        ]
        with patch('subprocess.run', side_effect=failures):
            for reason in ('adapter timed out', 'adapter failed with exit code 7'):
                assert reason in cli_error(*suggest_cli, adapter, source=PROPOSAL)

    def test_cli_adapter(self: Self) -> None:
        """Exercise an adapter through the CLI."""
        path = self.root / 'fixture.py'
        path.write_text(
            'import json, sys\n'
            'request = json.load(sys.stdin)\n'
            'assert "Square" in request["vocabulary"]\n'
            'print(json.dumps({"sentences": ["S is a square."]}))\n',
            encoding='utf-8',
        )
        result = invoke_json(dict, 'suggest', '-', '--adapter', path, source=PROPOSAL)
        assert result['status'] == 'review_required'


@InvalidInputSuite.cases(
    [
        ('  ', 'no sentences'),
        ('S has many sides.', 'expected an integer or Boolean'),
        ('Hello.', 'unsupported sentence'),
        ('It is a square.', 'unknown en individual'),
        ('S might be a rectangle.', 'unknown en relation'),
        ('S is a cube.', 'unknown en class'),
        ('S is a square. X is a circle.', 'one statement'),
        ('Every square is not a circle.', 'negative universal'),
        ('S is a square', 'one statement'),
        ('Ada mentors Bea.', 'lacks domain Example.Teacher'),
        ('No square has 4 sides.', 'class membership'),
        ('Q is a quadrilateral.\nQ has 0 sides.', 'expected PositiveInteger'),
        (
            'Q is a quadrilateral.\nQ has 3 sides.\nQ has 4 sides.',
            'incompatible values',
        ),
        ('Q is a person.\nQ has 4 sides.', 'lacks domain Example.Quadrilateral'),
    ],
)
class TestInvalidSentences(InvalidInputSuite):
    """Reject unsupported sentences and violations of schema constraints."""

    parse_input = staticmethod(compile_text)


# !SECTION
