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
from typing import Self
from unittest.mock import Mock, patch

import pytest

from modellang_core import (
    compile_text,
    parse,
    render_text,
    review,
    serialize,
    suggest,
    translate,
    v1,
)
from modellang_core.natural_language.lexicon import dictionary
from modellang_core.natural_language.translation import review_claim
from tests import EXAMPLES
from tests.support import InvalidInputSuite, checked_field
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
        """Require one candidate per line and check consistency on approval."""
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
        report = suggest('A.\nB.', 'en', provider)
        assert report['proof_status'] == 'NOT_RUN'
        with pytest.raises(ValueError, match='inconsistent premises'):
            review(json.dumps(report), '1,2', 'Example')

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


class TestClaimReview:
    """Keep proposed translations separate from evidence and verdicts."""

    @pytest.mark.parametrize(
        ('accept', 'status', 'premises'),
        [('3', 'UNKNOWN', []), ('2,3', 'UNKNOWN', [2]), ('1,2,3', 'PROVED', [1, 2])],
    )
    def test_claim(
        self: Self,
        accept: str,
        status: str,
        premises: list[int],
    ) -> None:
        """
        Withhold the claim and reason from the explicitly selected rows.

        Parameters
        ----------
        accept : str
            Reviewer selections.
        status : str
            Expected proof outcome.
        premises : list of int
            Only rows authorized to supply evidence.
        """
        report = invoke_json(
            dict,
            'suggest',
            EXAMPLES / 'semantics/claims.txt',
            '--adapter',
            EXAMPLES / 'semantics/demo_adapter.py',
        )
        assert report['translation_status'] == 'PENDING'
        assert report['proof_status'] == 'NOT_RUN'
        assert [r['number'] for r in report['items']] == [1, 2, 3]
        # A producer cannot grant itself additional approvals.
        report.update(accepted=[1, 2, 3], proof_status='PROVED')
        result = invoke_json(
            dict,
            'review',
            '-',
            '--accept',
            accept,
            '--claim',
            '3',
            source=json.dumps(report),
        )
        assert result['translation_status'] == 'APPROVED'
        assert result['proof_status'] == status
        assert result['premises'] == premises
        assert result['claim'] == 3
        assert result['normalized'] == report['items'][2]['normalized']

    def test_conflict(self: Self) -> None:
        """Show conflicting candidates before checking any combined theory."""
        source = 'S is a square.\nS is not a square.\nS is a rectangle.'
        with (
            patch('modellang_core.natural_language.translation.Prover') as prover,
            patch(
                'modellang_core.natural_language.translation.validated_closure',
            ) as close,
        ):
            doc = suggest(source, 'en', lambda r: {'sentences': r['sentences']})
            report = json.dumps(doc)
            with pytest.raises(ValueError, match='explicitly accepted'):
                review_claim(report, '1', 2)
            prover.assert_not_called()
            close.assert_not_called()
        assert review_claim(report, '1,2', 2)['proof_status'] == 'REFUTED'
        with pytest.raises(ValueError, match='inconsistent premises'):
            review_claim(report, '1,2,3', 3)
        assert 'axioms:' not in review(report, '1', 'Lesson')

    @pytest.mark.parametrize(
        ('source', 'reason'),
        [
            ('S is a square.\nS is a square.', 'repeated'),
            ('Is S a square?\nS is a rectangle.', 'cannot be premises'),
            ('S is a square.\nS might be a rectangle.', 'uncertain wording'),
        ],
    )
    def test_invalid_roles(
        self: Self,
        source: str,
        reason: str,
    ) -> None:
        """
        Reject circular support and nonassertive premises.

        Parameters
        ----------
        source : str
            Two proposed sentences.
        reason : str
            Required rejection diagnostic.
        """
        doc = suggest(
            source,
            'en',
            lambda r: {'sentences': r['sentences']},
            semantic=True,
        )
        with pytest.raises(ValueError, match=reason):
            review_claim(json.dumps(doc), '1,2', 2)

    @pytest.mark.parametrize(
        ('language', 'source'),
        [
            ('en', 'S is a square.\nNo square is a circle.\nS is not a circle.'),
            (
                'es',
                'Cada cuadrado es un rectángulo.\nS es un cuadrado.\n¿Es S un rectángulo?',
            ),
            ('en', 'A occurs before B.\nB occurs before C.\nA occurs before C.'),
        ],
    )
    def test_separate_goal(
        self: Self,
        language: str,
        source: str,
    ) -> None:
        """
        Check negative formulas, Spanish questions, and temporal relations.

        Parameters
        ----------
        language : str
            Candidate language.
        source : str
            Two supporting sentences and one claim.
        """
        doc = suggest(
            source,
            language,
            lambda r: {'sentences': r['sentences']},
            semantic=True,
        )
        result = review_claim(json.dumps(doc), '1,2,3', 3)
        assert result['proof_status'] == 'PROVED'
        assert result['premises'] == [1, 2]

    def test_tampering(self: Self) -> None:
        """Reject a changed target or a renumbered row before proof search."""
        doc = suggest('S is a square.', 'en', lambda r: {'sentences': r['sentences']})
        row = checked_field(doc, 'items', list)[0]
        with patch('modellang_core.natural_language.translation.Prover') as prover:
            row['number'] = 2
            with pytest.raises(ValueError, match='number'):
                review_claim(json.dumps(doc), '1', 1)
            row.update(number=1, proposal='S is a rectangle.')
            with pytest.raises(ValueError, match='meaning changed'):
                review_claim(json.dumps(doc), '1', 1)
            prover.assert_not_called()

    def test_universal(self: Self) -> None:
        """Keep quantified targets separate and preserve solver uncertainty."""
        source = (
            'Every square is a rectangle.\n'
            'Every rectangle is a quadrilateral.\n'
            'Every square is a quadrilateral.'
        )
        report = json.dumps(
            suggest(source, 'en', lambda r: {'sentences': r['sentences']}),
        )
        assert review_claim(report, '1,3', 3)['proof_status'] == 'UNKNOWN'
        assert review_claim(report, '1,2,3', 3)['proof_status'] == 'PROVED'
        with patch(
            'modellang_core.logic.proofs.prover.Prover.try_unsat',
            return_value=(None, 'timeout'),
        ):
            result = review_claim(report, '1,2,3', 3)
        assert result['proof_status'] == 'INCONCLUSIVE'
        assert result['reason'] == 'timeout'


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
