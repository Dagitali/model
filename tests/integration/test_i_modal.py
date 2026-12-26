"""
:mod:`tests.integration.test_i_modal` module.

Test modal laws on finite frames.

Notes
-----
Exercise frame conditions, countermodels, and worlds without successors.
"""

from collections.abc import Callable
from contextlib import nullcontext
from functools import partial
from itertools import product
from pathlib import Path
from typing import Self

import pytest

from modellang_core import Database, decode_modal, encode_modal, modal, parse
from modellang_core.editor import Doc, Workspace
from modellang_core.modal import Checker, parse_formula, query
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


validate_frame: Callable[[dict[str, object]], None] = modal.validate_frame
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
        document: Callable[[Path, str], Doc] = Doc
        workspace: Callable[[], Workspace] = Workspace
        doc = document((MODAL_DIR / 'weather.model').resolve(), WEATHER)
        diagnostics: Callable[[], list[object]] = doc.diagnostics
        proofs: Callable[[], list[object]] = doc.proofs
        complete: Callable[[Doc, dict[str, int]], list[dict[str, object]]] = (
            workspace().complete
        )
        assert not diagnostics()
        line = WEATHER.splitlines().index('    - necessarily Cloudy')
        assert 'necessarily' in {
            r['label'] for r in complete(doc, dict(line=line, character=6))
        }
        assert len(proofs()) == 7

    def test_english(self: Self) -> None:
        """Translate controlled modal sentences."""
        assert encode_modal('Alice might be a teacher.') == '◇Teacher(Alice)'
        with pytest.raises(ValueError, match='outside modal English'):
            encode_modal('Alice is probably a teacher.')
        with pytest.raises(ValueError, match='outside the reversible'):
            decode_modal('P ∧ Q')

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

    def test_laws_ignore_valuation(self: Self) -> None:
        """Test laws independently of the current valuation."""
        s = WEATHER.split('laws:')[0] + 'laws:\n  - Cloudy\n'
        assert modal_results(s)[-1]['status'] == 'REFUTED'

    def test_modal_translation(self: Self) -> None:
        """Preserve negation of a named proposition across all CLI forms."""
        text = 'It is not the case that Cloudy.'
        assert cli_output('modal', 'encode', text) == '¬Cloudy\n'
        assert cli_output('modal', 'decode', '¬Cloudy') == text + '\n'
        assert invoke_json(dict, 'modal', 'roundtrip', text) == {
            'formula': '¬Cloudy',
            'english': text,
            'verified': True,
        }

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
        make_checker: Callable[[dict[str, object]], Checker] = partial(
            Checker,
            law=True,
        )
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
            checker = make_checker(f)
            evaluate: Callable[[str, object], object] = checker.eval
            check: Callable[[object], dict[str, object]] = checker.check
            for w in 'AB':
                claim = evaluate(w, formula)
                valid = True
                for a, b in product([False, True], repeat=2):
                    val = dict(A=a, B=b)
                    premise = all(val[x] for x in edges[w])
                    conclusion = all(val[y] for x in edges[w] for y in edges[x])
                    valid &= not premise or conclusion
                assert (check(claim)['status'] == 'PROVED') == valid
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
