"""
:mod:`tests.integration.logic.test_i_modal` module.

Test modal laws on finite frames.

Notes
-----
Exercise frame conditions, countermodels, and worlds without successors.
"""

from contextlib import nullcontext
from itertools import product
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Database, parse, v1
from modellang_core.editor import Doc, Workspace
from modellang_core.logic.modal import Checker, parse_formula, query, validate_frame
from tests import EXAMPLES
from tests.support.cli import cli_output, invoke_json
from tests.support.examples import (
    InvalidParseSuite,
    modal_frame,
    modal_results,
    relations,
)
from tests.support.headers import compatibility_header
from tests.support.workspace import FileSuite

# SECTION: CONSTANTS


MODAL_DIR = EXAMPLES / 'modal'
WEATHER = (MODAL_DIR / 'weather.model').read_text(encoding='utf8')
T = (MODAL_DIR / 'nontransitive.model').read_text(encoding='utf8')
SELECT = (MODAL_DIR / 'selection.model').read_text(encoding='utf8')


# !SECTION


# SECTION: TESTS


class TestModal(FileSuite):
    """Exercise modal laws on finite frames."""

    filename = 'weather.modeldb'

    def test_actual(self: Self) -> None:
        """Evaluate the actual world."""
        f = modal_frame(WEATHER)
        for text, status in [
            ('@Raining', 'PROVED'),
            ('Raining', 'REFUTED'),
            ('◇Raining', 'REFUTED'),
        ]:
            assert query(f, 'Alternative', text)['status'] == status

    def test_aliases(self: Self) -> None:
        """Resolve modal operator aliases."""
        for a, b in [
            ('necessarily P', '[]P'),
            ('possibly P', '<>P'),
            ('impossibly P', '¬◇P'),
            ('actually P', '@P'),
            ('!(P & Q) -> R', '¬(P ∧ Q) ⇒ R'),
        ]:
            assert parse_formula(a) == parse_formula(b)

    def test_class_domain(self: Self) -> None:
        """Check the domain of class predicates."""
        f = modal_frame((MODAL_DIR / 'shapes.model').read_text(encoding='utf8'))
        assert query(f, 'Actual', 'Rectangle(ABCD)')['status'] == 'PROVED'
        with pytest.raises(ValueError):
            query(f, 'Actual', 'Square(X)')

    def test_cli(self: Self) -> None:
        """Run modal commands."""
        failures = {
            'open': 'UNKNOWN goal Actual / impossibly Sunny',
            'nontransitive': 'REFUTED law A',
        }
        for path in sorted(MODAL_DIR.glob('*.model')):
            expected = failures.pop(path.stem, None)
            output = cli_output('prove', path, expected=int(expected is not None))
            if expected:
                assert expected in output
        assert not failures
        file = MODAL_DIR / 'weather.model'
        result = invoke_json(dict, 'modal', 'ask', file, 'Actual', '□Cloudy')
        assert result['status'] == 'PROVED'

    def test_context(self: Self) -> None:
        """Keep modal reasoning local to its context."""
        f = modal_frame((MODAL_DIR / 'structures.model').read_text(encoding='utf8'))
        assert query(f, 'Spherical', 'ParallelPostulate')['status'] == 'UNKNOWN'
        assert query(f, 'Spherical', 'actually ParallelPostulate')['status'] == 'PROVED'
        assert query(f, 'Spherical', 'AngleSum = 180')['status'] == 'REFUTED'

    def test_db(self: Self) -> None:
        """Store and query modal frames."""
        goal = ('Weather', 'Actual', '◇Sunny')
        with Database(self.path, create=True) as db:
            db.load(WEATHER)
            db.load(WEATHER.replace('complete', 'open'))
            assert db.modal(*goal)['status'] == 'UNKNOWN'
            assert db.modal(*goal, 1)['status'] == 'REFUTED'
            assert not db.proof(1)
        result = invoke_json(dict, 'db', 'modal', self.path, *goal, '--at', '1')
        assert result['status'] == 'REFUTED'

    def test_dead_end(self: Self) -> None:
        """Evaluate a world with no successors."""
        f = modal_frame(SELECT)
        for term, status in [
            ('□P', 'PROVED'),
            ('◇P', 'REFUTED'),
            ('contingently P', 'REFUTED'),
        ]:
            assert query(f, 'Dry', term)['status'] == status
        with pytest.raises(ValueError, match='seriality'):
            parse(SELECT.replace('system: K', 'system: D'))

    def test_dead_end_membership(self: Self) -> None:
        """Keep vacuous necessity for valid individuals in a finite domain."""
        frame = modal_frame(SELECT.replace('system: K', 'domain: [Alice]'))
        assert query(frame, 'Dry', 'necessarily Teacher(Alice)')['status'] == 'PROVED'
        with pytest.raises(ValueError, match='nonempty modal domain'):
            query(modal_frame(SELECT), 'Dry', 'necessarily (Square ⊆ Rectangle)')

    @pytest.mark.parametrize(
        ('formula', 'reason'),
        [
            ('necessarily Teacher(Bob)', 'individual outside modal domain'),
            ('possibly (P and Teacher(Bob))', 'individual outside modal domain'),
            ('impossibly (P and P = 1)', 'mixed Boolean and integer use'),
            ('contingently (Bob knows P)', 'unknown agent Bob'),
        ],
    )
    def test_dead_end_references(
        self: Self,
        formula: str,
        reason: str,
    ) -> None:
        """
        Validate nested references even when no world is reached.

        Parameters
        ----------
        formula : str
            Modal expression with an invalid operand.
        reason : str
            Expected validation diagnostic.
        """
        frame = modal_frame(SELECT.replace('system: K', 'domain: [Alice]'))
        with pytest.raises(ValueError, match=reason):
            query(frame, 'Dry', formula)

    def test_distribution_and_four(self: Self) -> None:
        """Check distribution and the transitivity axiom."""
        for system in ('K', 'S4', 'S5'):
            s = WEATHER.replace('system: S4', 'system: ' + system)
            if system == 'S5':
                s = s.replace(
                    'Alternative: [Alternative]',
                    'Alternative: [Actual, Alternative]',
                )
            laws = [r['status'] for r in modal_results(s) if r.get('kind') == 'law']
            assert laws == ['PROVED', 'PROVED'], system

    def test_editor(self: Self) -> None:
        """Display modal results in the editor."""
        doc = Doc((MODAL_DIR / 'weather.model').resolve(), WEATHER)
        assert not doc.diagnostics()
        line = WEATHER.splitlines().index('    - necessarily Cloudy')
        assert 'necessarily' in {
            r['label'] for r in Workspace().complete(doc, dict(line=line, character=6))
        }
        assert len(doc.proofs()) == 7

    def test_frame_conditions(self: Self) -> None:
        """Verify the declared frame properties."""
        for edges, serial, trans in relations('ABC'):
            refl = all(w in row for w, row in edges.items())
            sym = all(a in edges[b] for a, row in edges.items() for b in row)
            for system, valid in dict(
                K=True,
                D=serial,
                T=refl,
                B=refl and sym,
                S4=refl and trans,
                S5=refl and sym and trans,
            ).items():
                with nullcontext() if valid else pytest.raises(ValueError):
                    validate_frame(dict(edges=edges, system=system))

    @pytest.mark.parametrize(
        ('original', 'replacement', 'reason'),
        [
            ('- ¬Raining', '- ¬', 'incomplete modal expression'),
            ('- ¬Raining', '- P and Q', 'signed Boolean facts'),
            ('facts: [Raining, Cloudy]', 'facts: [not]', 'incomplete modal expression'),
            ('- necessarily Cloudy', '- necessarily', 'incomplete modal expression'),
            ('- necessarily Cloudy', '- Bob knows P', 'unknown agent Bob'),
            ('- □P ⇒ □□P', '- P and P = 1', 'mixed Boolean and integer use'),
            ('- GroundWet', '- A ⊆ B', 'nonempty modal domain'),
            ('- □P ⇒ □□P', '- □P ⇒', 'incomplete modal expression'),
            ('- Raining', '- P and', 'incomplete modal expression'),
            ('- Raining ⇒ GroundWet', '- Raining ⇒', 'incomplete modal expression'),
            ('- GroundWet', '- GroundWet &', 'incomplete modal expression'),
            ('system: S4', 'system: Bad', 'unknown modal system'),
            ('actual: Actual', 'actual: Missing', 'unknown actual world'),
            ('valuation: complete', 'valuation: closed', 'expected open or complete'),
            ('valuation: complete', 'domain: [A, A]', 'expected distinct identifiers'),
            ('valuation: complete', 'mode: open', 'unknown modal option'),
            ('facts: [Raining, Cloudy]', 'context: Missing', 'unknown context'),
            ('facts: [Raining, Cloudy]', 'at: 2024-02-30', 'day'),
            ('facts: [Raining, Cloudy]', 'at: 2024-02-29', 'requires a dated timeline'),
            ('facts: [Raining, Cloudy]', 'date: 2024-02-29', 'unknown world field'),
            (
                'facts: [Raining, Cloudy]',
                'facts: [P, P]',
                'expected distinct identifiers',
            ),
            ('Alternative: [Alternative]', 'Alternative: []', 'requires reflexivity'),
            ('Alternative: [Alternative]', 'Alternative: Missing', 'bracketed list'),
            (
                'Alternative: [Alternative]',
                'Alternative: [Alternative, Missing]',
                'unknown accessible world',
            ),
        ],
    )
    def test_frame_diagnostics(
        self: Self,
        original: str,
        replacement: str,
        reason: str,
    ) -> None:
        """
        Locate invalid options, fields, formulas, and accessibility rows.

        Parameters
        ----------
        original : str
            Valid declaration in the weather example.
        replacement : str
            Invalid declaration to locate.
        reason : str
            Expected explanation fragment.
        """
        source = WEATHER.replace(original, replacement, 1)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert error['code'] == 'E001'
        assert reason in error['message']
        assert source.splitlines()[error['line'] - 1].strip() == replacement

    def test_imported_law(self: Self) -> None:
        """Locate a malformed law in its source module through SDK v1."""
        library = self.root / 'weather.model'
        source = WEATHER.replace('□P ⇒ □□P', '□P ⇒')
        library.write_text(source, encoding='utf8')
        entry = self.root / 'entry.model'
        entry.write_text(
            'ontology: Root\nversion: 1\nimports:\n  lib: weather.model\n',
            encoding='utf8',
        )
        with pytest.raises(v1.SDKError, match='incomplete modal expression') as caught:
            v1.check(file=entry)
        error = caught.value
        assert error.code == 'MODEL_ERROR'
        path = error.details['path']
        assert isinstance(path, str) and Path(path).samefile(library)
        assert error.details['line'] == source.splitlines().index('  - □P ⇒') + 1
        assert error.details['column'] == 3

    def test_imported_world_date(self: Self) -> None:
        """Keep the imported file and source line for a bad world date."""
        history = self.root / 'history.model'
        source = (MODAL_DIR / history.name).read_text(encoding='utf8')
        history.write_text(source.replace('2020-01-01', '2024-02-30'), encoding='utf8')
        entry = self.root / 'entry.model'
        entry.write_text(
            'ontology: Root\nversion: 1\nimports:\n  lib: history.model\n',
            encoding='utf8',
        )
        (error,) = invoke_json(list, 'lint', entry, '--json', expected=2)
        assert Path(error['path']).samefile(history)
        assert error['source'].strip() == 'at: 2024-02-30'
        assert error['line'] == source.splitlines().index('    at: 2020-01-01') + 1

    def test_independent_formula_sorts(self: Self) -> None:
        """Keep symbol types local to each law and proof request."""
        source = WEATHER.replace('□P ⇒ □□P', 'P = 1 or not P = 1')
        source = source.replace('necessarily Cloudy', 'P or not P')
        source = source.replace('possibly Raining', 'P = 1 or not P = 1')
        assert all(result['status'] == 'PROVED' for result in modal_results(source))

    def test_laws_ignore_valuation(self: Self) -> None:
        """Test laws independently of the current valuation."""
        s = WEATHER.split('laws:')[0] + 'laws:\n  - Cloudy\n'
        assert modal_results(s)[-1]['status'] == 'REFUTED'

    def test_nontransitive(self: Self) -> None:
        """Find a witness to nontransitivity."""
        report = modal_results(T)[0]
        assert report['status'] == 'REFUTED'
        assert report['world'] == 'A'
        assert report['countermodel']['assignment'] == {
            'A': {'P': True},
            'B': {'P': True},
            'C': {'P': False},
        }
        with pytest.raises(ValueError, match='transitivity'):
            parse(T.replace('system: T', 'system: S4'))

    def test_open(self: Self) -> None:
        """Keep undecided world facts open."""
        for mode, expected in [('open', 'UNKNOWN'), ('complete', 'PROVED')]:
            frame = modal_frame(WEATHER.replace('complete', mode))
            assert query(frame, 'Actual', 'impossibly Sunny')['status'] == expected

    def test_sandbox(self: Self) -> None:
        """Isolate hypothetical changes to a frame."""
        answer = modal_results(WEATHER)[-1]
        assert answer['status'] == 'PROVED'
        assert query(modal_frame(WEATHER), 'Actual', 'GroundWet')['status'] == 'REFUTED'
        changed = WEATHER.replace('Raining ⇒ GroundWet', 'Raining ⇒ Windy')
        assert modal_results(changed)[-1]['status'] == 'UNKNOWN'

    @pytest.mark.parametrize(
        ('original', 'replacement', 'reason'),
        [
            ('from: Actual', 'from: Missing', 'unknown scenario origin'),
            ('select: accessible', 'select: nearest', 'declare select: accessible'),
            ('assuming:\n      - Raining', 'assuming: Raining', 'nonempty assuming'),
        ],
    )
    def test_scenario_diagnostics(
        self: Self,
        original: str,
        replacement: str,
        reason: str,
    ) -> None:
        """
        Locate invalid counterfactual fields within the scenario.

        Parameters
        ----------
        original : str
            Valid selection field.
        replacement : str
            Invalid field to locate.
        reason : str
            Expected diagnostic fragment.
        """
        source = SELECT.replace(original, replacement)
        (error,) = invoke_json(list, 'lint', '-', '--json', source=source, expected=2)
        assert reason in error['message']
        assert error['source'].strip() == replacement

    def test_selection(self: Self) -> None:
        """Select the requested world."""
        assert modal_results(SELECT)[0]['status'] == 'PROVED'
        with pytest.raises(ValueError, match='compatible'):
            parse(SELECT.replace('[Rainy, Dry]', '[Dry]'))
        with pytest.raises(ValueError, match='select'):
            parse(SELECT.replace('    select: accessible\n', ''))

    def test_time(self: Self) -> None:
        """Combine temporal and modal conditions."""
        f = modal_frame((MODAL_DIR / 'history.model').read_text(encoding='utf8'))
        assert query(f, 'Now', 'Teacher(Alice)')['status'] == 'PROVED'
        assert query(f, 'Then', 'Teacher(Alice)')['status'] == 'REFUTED'

    def test_truthtable(self: Self) -> None:
        """Compare modal results with truth tables."""
        formula = parse_formula('□P ⇒ □□P')
        for edges, _, transitive in relations('AB'):
            valid_worlds = []
            f: dict[str, object] = dict(
                edges=edges,
                actual='A',
                valuation='open',
                domain=[],
                worlds={'A': [], 'B': []},
            )
            checker = Checker(f, law=True)
            for w in 'AB':
                claim = checker.eval(w, formula)
                valid = True
                for a, b in product([False, True], repeat=2):
                    val = dict(A=a, B=b)
                    premise = all(val[x] for x in edges[w])
                    conclusion = all(val[y] for x in edges[w] for y in edges[x])
                    valid &= not premise or conclusion
                assert (checker.check(claim)['status'] == 'PROVED') == valid
                valid_worlds.append(valid)
            assert all(valid_worlds) == transitive


@InvalidParseSuite.cases(
    [
        ('version: 1', compatibility_header(19), 'unknown section modal'),
        ('system: S4', 'system: S5', 'requires symmetry'),
        ('actual: Actual', 'actual: Missing', 'unknown actual world Missing'),
        ('¬Raining', '¬Raining\n      - Raining', 'inconsistent modal premises'),
        ('necessarily Cloudy', '□(P', 'incomplete modal expression'),
        ('Actual: [Actual, Alternative]', 'Actual: [Missing]', 'requires reflexivity'),
        (
            'Actual: [Actual, Alternative]',
            'Actual: [Actual, Missing]',
            'unknown accessible world Missing',
        ),
    ],
)
class TestInvalidModalFrames(InvalidParseSuite):
    """Reject invalid modal frames during parsing."""

    example = WEATHER, MODAL_DIR / 'weather.model'


# !SECTION
