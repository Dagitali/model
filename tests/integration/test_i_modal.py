"""
:mod:`tests.integration.test_i_modal` module.

Test modal laws on finite frames.

Notes
-----
Exercise frame conditions, countermodels and worlds without successors.
"""

import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Self

import pytest

from modellang_core import Database, decode_modal, encode_modal, parse
from modellang_core.editor import Doc, Workspace
from modellang_core.modal import Checker, parse_formula, query, validate_frame
from tests.support.cli import invoke
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


ROOT = Path('examples/modal')
WEATHER = (ROOT / 'weather.model').read_text()
T = (ROOT / 'nontransitive.model').read_text()
SELECT = (ROOT / 'selection.model').read_text()


# !SECTION


# SECTION: FIXTURES


def frame(src: str) -> dict[str, Any]:
    """
    Extract the compiled frame from a modal example.

    Parameters
    ----------
    src : str
        Source text to interpret.

    Returns
    -------
    dict
        Worlds and relations for the active namespace.
    """
    name, facts, _, _ = parse(src)
    assert hasattr(facts, 'schema')
    result = facts.schema['modal'][name]
    assert isinstance(result, dict)
    return result


# !SECTION


# SECTION: TESTS


class TestModal:
    """Exercise modal laws on finite frames."""

    def test_frame_conditions(self: Self) -> None:
        """Verify the declared frame properties."""
        names = 'ABC'
        for mask in range(512):
            edges = {
                w: [v for j, v in enumerate(names) if mask & (1 << (3 * i + j))]
                for i, w in enumerate(names)
            }
            serial = all(edges.values())
            refl = all(w in edges[w] for w in names)
            sym = all(
                (a in edges[b]) == (b in edges[a]) for a, b in product(names, repeat=2)
            )
            trans = all(
                not (b in edges[a] and c in edges[b]) or c in edges[a]
                for a, b, c in product(names, repeat=3)
            )
            for system, valid in dict(
                K=True,
                D=serial,
                T=refl,
                B=refl and sym,
                S4=refl and trans,
                S5=refl and sym and trans,
            ).items():
                f = dict(edges=edges, system=system)
                if valid:
                    validate_frame(f)
                else:
                    with pytest.raises(ValueError):
                        validate_frame(f)

    def test_nontransitive(self: Self) -> None:
        """Find a witness to nontransitivity."""
        report = parse(T)[1].modal_results[0]
        assert report['status'] == 'REFUTED'
        assert report['world'] == 'A'
        assert report['countermodel']['assignment'] == {
            'A': {'P': True},
            'B': {'P': True},
            'C': {'P': False},
        }
        with pytest.raises(ValueError, match='transitivity'):
            parse(T.replace('system: T', 'system: S4'))

    def test_distribution_and_four(self: Self) -> None:
        """Check distribution and the transitivity axiom."""
        for system in ('K', 'S4', 'S5'):
            s = WEATHER.replace('system: S4', 'system: ' + system)
            if system == 'S5':
                s = s.replace(
                    'Alternative: [Alternative]',
                    'Alternative: [Actual, Alternative]',
                )
            assert all(
                r['status'] == 'PROVED'
                for r in parse(s)[1].modal_results
                if r.get('kind') == 'law'
            )

    def test_laws_ignore_valuation(self: Self) -> None:
        """Test laws independently of the current valuation."""
        s = WEATHER.split('laws:')[0] + 'laws:\n  - Cloudy\n'
        assert parse(s)[1].modal_results[-1]['status'] == 'REFUTED'

    def test_dead_end(self: Self) -> None:
        """Evaluate a world with no successors."""
        f = frame(SELECT)
        for term, status in [
            ('□P', 'PROVED'),
            ('◇P', 'REFUTED'),
            ('contingently P', 'REFUTED'),
        ]:
            assert query(f, 'Dry', term)['status'] == status
        with pytest.raises(ValueError, match='seriality'):
            parse(SELECT.replace('system: K', 'system: D'))

    def test_open(self: Self) -> None:
        """Keep undecided world facts open."""
        open_frame = frame(WEATHER.replace('complete', 'open'))
        assert query(open_frame, 'Actual', 'impossibly Sunny')['status'] == 'UNKNOWN'
        assert query(frame(WEATHER), 'Actual', 'impossibly Sunny')['status'] == 'PROVED'

    def test_actual(self: Self) -> None:
        """Evaluate the actual world."""
        f = frame(WEATHER)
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

    def test_truthtable(self: Self) -> None:
        """Compare modal results with truth tables."""
        for mask in range(16):
            edges = {
                w: [v for j, v in enumerate('AB') if mask & (1 << (2 * i + j))]
                for i, w in enumerate('AB')
            }
            f = dict(
                edges=edges,
                actual='A',
                valuation='open',
                domain=[],
                worlds={'A': [], 'B': []},
            )
            checker = Checker(f, law=True)
            for w in 'AB':
                claim = checker.eval(w, parse_formula('□P ⇒ □□P'))
                valid = True
                for a, b in product([False, True], repeat=2):
                    val = dict(A=a, B=b)
                    premise = all(val[x] for x in edges[w])
                    conclusion = all(val[y] for x in edges[w] for y in edges[x])
                    valid &= not premise or conclusion
                assert (checker.check(claim)['status'] == 'PROVED') == valid

    def test_sandbox(self: Self) -> None:
        """Isolate hypothetical changes to a frame."""
        answer = parse(WEATHER)[1].modal_results[-1]
        assert answer['status'] == 'PROVED'
        assert query(frame(WEATHER), 'Actual', 'GroundWet')['status'] == 'REFUTED'
        changed = WEATHER.replace('Raining ⇒ GroundWet', 'Raining ⇒ Windy')
        assert parse(changed)[1].modal_results[-1]['status'] == 'UNKNOWN'

    def test_selection(self: Self) -> None:
        """Select the requested world."""
        assert parse(SELECT)[1].modal_results[0]['status'] == 'PROVED'
        with pytest.raises(ValueError, match='compatible'):
            parse(SELECT.replace('[Rainy, Dry]', '[Dry]'))
        with pytest.raises(ValueError, match='select'):
            parse(SELECT.replace('    select: accessible\n', ''))

    def test_english(self: Self) -> None:
        """Translate controlled modal sentences."""
        for sentence in (
            'Necessarily, every square is a rectangle.',
            'It is possible that Alice is a teacher.',
            'Alice cannot be a student.',
            'Alice might be a teacher.',
            'Alice must be a person.',
            'If it rains, the ground must be wet.',
        ):
            formula = encode_modal(sentence)
            assert parse_formula(formula) == parse_formula(
                encode_modal(decode_modal(formula)),
            )
        assert encode_modal('Alice might be a teacher.') == '◇Teacher(Alice)'
        with pytest.raises(ValueError):
            encode_modal('Alice is probably a teacher.')
        with pytest.raises(ValueError):
            decode_modal('P ∧ Q')

    def test_context(self: Self) -> None:
        """Keep modal reasoning local to its context."""
        f = frame((ROOT / 'structures.model').read_text())
        assert query(f, 'Spherical', 'ParallelPostulate')['status'] == 'UNKNOWN'
        assert query(f, 'Spherical', 'actually ParallelPostulate')['status'] == 'PROVED'
        assert query(f, 'Spherical', 'AngleSum = 180')['status'] == 'REFUTED'

    def test_time(self: Self) -> None:
        """Combine temporal and modal conditions."""
        f = frame((ROOT / 'history.model').read_text())
        assert query(f, 'Now', 'Teacher(Alice)')['status'] == 'PROVED'
        assert query(f, 'Then', 'Teacher(Alice)')['status'] == 'REFUTED'

    def test_class_domain(self: Self) -> None:
        """Check the domain of class predicates."""
        f = frame((ROOT / 'shapes.model').read_text())
        assert query(f, 'Actual', 'Rectangle(ABCD)')['status'] == 'PROVED'
        with pytest.raises(ValueError):
            query(f, 'Actual', 'Square(X)')

    @pytest.mark.parametrize(
        's',
        (
            WEATHER.replace('version: 1', compatibility_header(19)),
            WEATHER.replace('system: S4', 'system: S5'),
            WEATHER.replace('actual: Actual', 'actual: Missing'),
            WEATHER.replace('¬Raining', '¬Raining\n      - Raining'),
            WEATHER.replace('necessarily Cloudy', '□(P'),
            WEATHER.replace('Actual: [Actual, Alternative]', 'Actual: [Missing]'),
        ),
    )
    def test_invalid(
        self: Self,
        s: str,
    ) -> None:
        """
        Reject invalid modal declarations.

        Parameters
        ----------
        s : str
            Input for this case.
        """
        with pytest.raises(ValueError):
            parse(s)

    def test_db(self: Self) -> None:
        """Store and query modal frames."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'weather.modeldb'
            with Database(path, create=True) as db:
                db.load(WEATHER)
                db.load(WEATHER.replace('complete', 'open'))
                assert db.modal('Weather', 'Actual', '◇Sunny')['status'] == 'UNKNOWN'
                assert db.modal('Weather', 'Actual', '◇Sunny', 1)['status'] == 'REFUTED'
                assert len(db.proof(1)) == 0
            code, out, err = invoke(
                'db',
                'modal',
                str(path),
                'Weather',
                'Actual',
                '◇Sunny',
                '--at',
                '1',
            )
            assert code == 0, err
            assert json.loads(out)['status'] == 'REFUTED'

    def test_editor(self: Self) -> None:
        """Display modal results in the editor."""
        doc = Doc((ROOT / 'weather.model').resolve(), WEATHER)
        assert not doc.diagnostics()
        line = WEATHER.splitlines().index('    - necessarily Cloudy')
        assert 'necessarily' in {
            r['label'] for r in Workspace().complete(doc, dict(line=line, character=6))
        }
        assert len(doc.proofs()) == 7

    def test_cli(self: Self) -> None:
        """Run modal commands."""
        for f in ROOT.glob('*.model'):
            code, out, err = invoke('prove', str(f))
            expected = {
                'open': 'UNKNOWN goal Actual / impossibly Sunny',
                'nontransitive': 'REFUTED law A',
            }.get(f.stem)
            assert code == int(expected is not None), err + out
            if expected:
                assert expected in out
        code, out, err = invoke(
            'modal',
            'ask',
            str(ROOT / 'weather.model'),
            'Actual',
            '□Cloudy',
        )
        assert code == 0, err
        assert json.loads(out)['status'] == 'PROVED'


# !SECTION
