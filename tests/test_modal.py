"""
:mod:`tests.test_modal` module.

Test modal laws on finite frames.

Notes
-----
Exercise frame conditions, countermodels and worlds without successors.
"""

import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Database, decode_modal, encode_modal, parse
from modellang_core.editor import Doc, Workspace
from modellang_core.modal import Checker, parse_formula, query, validate_frame
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path('examples/modal')
WEATHER = (ROOT / 'weather.model').read_text()
T = (ROOT / 'nontransitive.model').read_text()
SELECT = (ROOT / 'selection.model').read_text()


# !SECTION


# SECTION: FIXTURES


def frame(src):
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
    return facts.schema['modal'][name]


# !SECTION


# SECTION: TESTS


class ModalTests(TestCase):
    """Exercise modal laws on finite frames."""

    def test_frame_conditions(self):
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
                    with self.assertRaises(ValueError):
                        validate_frame(f)

    def test_nontransitive(self):
        """Find a witness to nontransitivity."""
        report = parse(T)[1].modal_results[0]
        self.assertEqual(report['status'], 'REFUTED')
        self.assertEqual(report['world'], 'A')
        self.assertEqual(
            report['countermodel']['assignment'],
            {'A': {'P': True}, 'B': {'P': True}, 'C': {'P': False}},
        )
        with self.assertRaisesRegex(ValueError, 'transitivity'):
            parse(T.replace('system: T', 'system: S4'))

    def test_distribution_and_four(self):
        """Check distribution and the transitivity axiom."""
        for system in ('K', 'S4', 'S5'):
            s = WEATHER.replace('system: S4', 'system: ' + system)
            if system == 'S5':
                s = s.replace(
                    'Alternative: [Alternative]',
                    'Alternative: [Actual, Alternative]',
                )
            self.assertTrue(
                all(
                    r['status'] == 'PROVED'
                    for r in parse(s)[1].modal_results
                    if r.get('kind') == 'law'
                ),
            )

    def test_laws_ignore_valuation(self):
        """Test laws independently of the current valuation."""
        s = WEATHER.split('laws:')[0] + 'laws:\n  - Cloudy\n'
        self.assertEqual(parse(s)[1].modal_results[-1]['status'], 'REFUTED')

    def test_dead_end(self):
        """Evaluate a world with no successors."""
        f = frame(SELECT)
        for term, status in [
            ('□P', 'PROVED'),
            ('◇P', 'REFUTED'),
            ('contingently P', 'REFUTED'),
        ]:
            self.assertEqual(query(f, 'Dry', term)['status'], status)
        with self.assertRaisesRegex(ValueError, 'seriality'):
            parse(SELECT.replace('system: K', 'system: D'))

    def test_open(self):
        """Keep undecided world facts open."""
        open_frame = frame(WEATHER.replace('complete', 'open'))
        self.assertEqual(
            query(open_frame, 'Actual', 'impossibly Sunny')['status'],
            'UNKNOWN',
        )
        self.assertEqual(
            query(frame(WEATHER), 'Actual', 'impossibly Sunny')['status'],
            'PROVED',
        )

    def test_actual(self):
        """Evaluate the actual world."""
        f = frame(WEATHER)
        for text, status in [
            ('@Raining', 'PROVED'),
            ('Raining', 'REFUTED'),
            ('◇Raining', 'REFUTED'),
        ]:
            self.assertEqual(query(f, 'Alternative', text)['status'], status)

    def test_aliases(self):
        """Resolve modal operator aliases."""
        for a, b in [
            ('necessarily P', '[]P'),
            ('possibly P', '<>P'),
            ('impossibly P', '¬◇P'),
            ('actually P', '@P'),
            ('!(P & Q) -> R', '¬(P ∧ Q) ⇒ R'),
        ]:
            self.assertEqual(parse_formula(a), parse_formula(b))

    def test_truthtable(self):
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
                self.assertEqual(checker.check(claim)['status'] == 'PROVED', valid)

    def test_sandbox(self):
        """Isolate hypothetical changes to a frame."""
        answer = parse(WEATHER)[1].modal_results[-1]
        self.assertEqual(answer['status'], 'PROVED')
        self.assertEqual(
            query(frame(WEATHER), 'Actual', 'GroundWet')['status'],
            'REFUTED',
        )
        changed = WEATHER.replace('Raining ⇒ GroundWet', 'Raining ⇒ Windy')
        self.assertEqual(parse(changed)[1].modal_results[-1]['status'], 'UNKNOWN')

    def test_selection(self):
        """Select the requested world."""
        self.assertEqual(parse(SELECT)[1].modal_results[0]['status'], 'PROVED')
        with self.assertRaisesRegex(ValueError, 'compatible'):
            parse(SELECT.replace('[Rainy, Dry]', '[Dry]'))
        with self.assertRaisesRegex(ValueError, 'select'):
            parse(SELECT.replace('    select: accessible\n', ''))

    def test_english(self):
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
            self.assertEqual(
                parse_formula(formula),
                parse_formula(encode_modal(decode_modal(formula))),
            )
        self.assertEqual(encode_modal('Alice might be a teacher.'), '◇Teacher(Alice)')
        with self.assertRaises(ValueError):
            encode_modal('Alice is probably a teacher.')
        with self.assertRaises(ValueError):
            decode_modal('P ∧ Q')

    def test_context(self):
        """Keep modal reasoning local to its context."""
        f = frame((ROOT / 'structures.model').read_text())
        self.assertEqual(
            query(f, 'Spherical', 'ParallelPostulate')['status'],
            'UNKNOWN',
        )
        self.assertEqual(
            query(f, 'Spherical', 'actually ParallelPostulate')['status'],
            'PROVED',
        )
        self.assertEqual(query(f, 'Spherical', 'AngleSum = 180')['status'], 'REFUTED')

    def test_time(self):
        """Combine temporal and modal conditions."""
        f = frame((ROOT / 'history.model').read_text())
        self.assertEqual(query(f, 'Now', 'Teacher(Alice)')['status'], 'PROVED')
        self.assertEqual(query(f, 'Then', 'Teacher(Alice)')['status'], 'REFUTED')

    def test_class_domain(self):
        """Check the domain of class predicates."""
        f = frame((ROOT / 'shapes.model').read_text())
        self.assertEqual(query(f, 'Actual', 'Rectangle(ABCD)')['status'], 'PROVED')
        with self.assertRaises(ValueError):
            query(f, 'Actual', 'Square(X)')

    def test_invalid(self):
        """Reject invalid modal declarations."""
        for s in (
            WEATHER.replace('version: 1', compatibility_header(19)),
            WEATHER.replace('system: S4', 'system: S5'),
            WEATHER.replace('actual: Actual', 'actual: Missing'),
            WEATHER.replace('¬Raining', '¬Raining\n      - Raining'),
            WEATHER.replace('necessarily Cloudy', '□(P'),
            WEATHER.replace('Actual: [Actual, Alternative]', 'Actual: [Missing]'),
        ):
            with self.subTest(source=s), self.assertRaises(ValueError):
                parse(s)

    def test_db(self):
        """Store and query modal frames."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'weather.modeldb'
            with Database(path, create=True) as db:
                db.load(WEATHER)
                db.load(WEATHER.replace('complete', 'open'))
                self.assertEqual(
                    db.modal('Weather', 'Actual', '◇Sunny')['status'],
                    'UNKNOWN',
                )
                self.assertEqual(
                    db.modal('Weather', 'Actual', '◇Sunny', 1)['status'],
                    'REFUTED',
                )
                self.assertEqual(len(db.proof(1)), 0)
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
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)['status'], 'REFUTED')

    def test_editor(self):
        """Display modal results in the editor."""
        doc = Doc((ROOT / 'weather.model').resolve(), WEATHER)
        self.assertFalse(doc.diagnostics())
        line = WEATHER.splitlines().index('    - necessarily Cloudy')
        self.assertIn(
            'necessarily',
            {
                r['label']
                for r in Workspace().complete(doc, dict(line=line, character=6))
            },
        )
        self.assertEqual(len(doc.proofs()), 7)

    def test_cli(self):
        """Run modal commands."""
        for f in ROOT.glob('*.model'):
            code, out, err = invoke('prove', str(f))
            expected = {
                'open': 'UNKNOWN goal Actual / impossibly Sunny',
                'nontransitive': 'REFUTED law A',
            }.get(f.stem)
            self.assertEqual(code, int(expected is not None), err + out)
            if expected:
                self.assertIn(expected, out)
        code, out, err = invoke(
            'modal',
            'ask',
            str(ROOT / 'weather.model'),
            'Actual',
            '□Cloudy',
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)['status'], 'PROVED')


# !SECTION
