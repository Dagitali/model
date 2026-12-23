"""
:mod:`tests.test_reasoning` module.

Test the shared reasoning request contract.

Notes
-----
Compare outcomes across engines, command interfaces and SDK v1.
"""

import json
from pathlib import Path
from unittest import TestCase

from modellang_core import v1
from modellang_core.protocol import dispatch
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/reasoning.model'
LOGIC = ROOT / 'examples/negation.model'
SRC = FILE.read_text()
MIX = 'entropy(Sunny) = 2 * probability(Sunny)'


# !SECTION


# SECTION: TESTS


class ReasoningTests(TestCase):
    """Exercise the shared reasoning request contract."""

    def test_combined(self):
        """Combine reasoning requests in one model."""
        r = v1.infer('prove', MIX, source=SRC)
        self.assertEqual(r['engines'], ['information', 'probability'])
        self.assertEqual(r['status'], 'PROVED')
        self.assertEqual(r['evidence'][0]['unit'], 'bits')
        self.assertEqual(r['evidence'][1]['worlds'], {'Clear': '1/2'})
        self.assertEqual(r['evidence'][-1], dict(left='1', operator='=', right='1'))
        self.assertEqual(
            v1.infer('prove', MIX.replace('2 *', '3 *'), source=SRC)['status'],
            'REFUTED',
        )

    def test_interfaces(self):
        """Compare results across client interfaces."""
        expected = v1.infer('prove', MIX, file=FILE)
        code, out, err = invoke('infer', 'prove', str(FILE), MIX, '--json')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(json.loads(out), expected)
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=f':infer prove {MIX} --json\n:quit\n',
        )
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(json.loads(out), expected)
        self.assertEqual(
            dispatch(
                dict(
                    version=1,
                    id='1',
                    method='infer',
                    params=dict(operation='prove', expression=MIX, source=SRC),
                ),
            )['result'],
            expected,
        )

    def test_entailment(self):
        """Check logical entailment."""
        for goal, status in [
            ('Tile is_a Square', 'PROVED'),
            ('Tile is_a Circle', 'DISPROVED'),
            ('Tile is_a Blue', 'UNKNOWN'),
        ]:
            r = v1.infer('prove', goal, file=LOGIC)
            self.assertEqual(r['status'], status)
            self.assertEqual(
                r['evidence'][0]['explanation'],
                v1.ask(
                    goal,
                    file=LOGIC,
                )['explanation'],
            )
            self.assertEqual(
                invoke('infer', 'prove', str(LOGIC), goal)[0],
                int(status != 'PROVED'),
            )

    def test_query(self):
        """Project query bindings."""
        for query in ['?x where ?x is_a Square', '?x where ?x is_a Circle']:
            r = v1.infer('select', query, file=LOGIC)
            self.assertEqual(r['rows'], v1.select(query, file=LOGIC)['rows'])
            self.assertEqual(r['columns'], ['?x'])
            self.assertEqual(r['status'], 'ANSWERED')

    def test_category(self):
        """Evaluate a category request."""
        r = v1.infer(
            'prove',
            'flip is_a cat.Isomorphism',
            file=ROOT / 'examples/math/category.model',
        )
        self.assertEqual(r['status'], 'PROVED')

    def test_modal(self):
        """Evaluate a modal request."""
        self.assertEqual(
            v1.infer('prove', 'Sunny', engine='modal', source=SRC)['status'],
            'PROVED',
        )
        r = v1.infer('prove', 'Sunny', world='Overcast', source=SRC)
        self.assertEqual(r['status'], 'REFUTED')
        self.assertIn('countermodel', r['evidence'][0])
        r = v1.infer(
            'prove',
            'Bob knows Raining',
            file=ROOT / 'examples/modal/agents.model',
        )
        self.assertEqual(
            r['evidence'][0]['alternatives'][0]['worlds'],
            ['Actual', 'Dry'],
        )

    def test_causal(self):
        """Evaluate an intervention request."""
        r = v1.infer(
            'evaluate',
            'effect(Shop, Promotion on Sale)',
            engine='causal',
            file=ROOT / 'examples/probability/causal.model',
        )
        self.assertEqual(r['value'], '1/5')
        self.assertIn('treated', r['evidence'][0])

    def test_symbolic(self):
        """Check a symbolic request."""
        r = v1.infer(
            'prove',
            'probability(A) >= 0',
            source='ontology: Events\nversion: 1\n',
        )
        self.assertEqual(r['status'], 'PROVED')
        self.assertEqual(r['method'], 'symbolic event masses')

    def test_explicit(self):
        """Honor explicit engine selection."""
        for engine, expr, value in [
            ('fuzzy', 'degree(Warm, 24)', '3/5'),
            ('probability', 'probability(Sunny)', '1/2'),
            ('information', 'entropy(Sunny)', '1'),
        ]:
            r = v1.infer('evaluate', expr, source=SRC, engine=engine)
            self.assertEqual(r, v1.infer('evaluate', expr, source=SRC))
            self.assertEqual(r['value'], value)
            self.assertEqual(r['status'], 'EVALUATED')

    def test_rejected(self):
        """Reject unsupported reasoning requests."""
        for op, expr, kw, code in [
            ('prove', MIX, dict(engine='information'), 'ENGINE_MISMATCH'),
            ('prove', 'degree(Warm, 24) = probability(Sunny)', {}, 'ENGINE_MISMATCH'),
            ('evaluate', 'entropy(Sunny)', dict(world='Clear'), 'ENGINE_MISMATCH'),
            (
                'select',
                '?x where ?x is_a Square',
                dict(engine='modal'),
                'ENGINE_MISMATCH',
            ),
            ('prove', 'Sunny', dict(world='Missing'), 'MODEL_ERROR'),
            ('prove', 'Sunny', dict(engine='other'), 'INVALID_PARAMS'),
            ('prove', 'Sunny\nfacts:', {}, 'INVALID_PARAMS'),
            ('bad', 'Sunny', {}, 'INVALID_PARAMS'),
            ('evaluate', 'entropy(', {}, 'MODEL_ERROR'),
        ]:
            with self.subTest(expr=expr), self.assertRaises(v1.SDKError) as cm:
                v1.infer(op, expr, source=SRC, **kw)
            self.assertEqual(cm.exception.code, code)

    def test_diagnostics(self):
        """Preserve reasoning diagnostics."""
        code, out, err = invoke(
            'infer',
            'evaluate',
            str(FILE),
            'entropy(Sunny)',
            '--engine',
            'logic',
            '--json',
        )
        self.assertEqual((code, out), (2, ''))
        self.assertEqual(json.loads(err)['error']['code'], 'ENGINE_MISMATCH')
        for key in ('other', 'query'):
            params = dict(operation='prove', expression=MIX, source=SRC)
            params[key] = 'bad'
            r = dispatch(dict(version=1, id='1', method='infer', params=params))
            self.assertEqual(r['error']['code'], 'INVALID_PARAMS')

    def test_help(self):
        """Display inference help."""
        for op in ['prove', 'evaluate', 'select']:
            self.assertIn('--engine', invoke('infer', op, '--help')[1])
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/reasoning.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        self.assertIn('PROVED [information, probability]', out)
        self.assertIn(':infer select', out)

    def test_json_usage_error(self):
        """Return structured errors for invalid JSON requests."""
        code, out, err = invoke('infer', 'prove', '--json')
        self.assertEqual((code, out), (2, ''))
        self.assertEqual(json.loads(err)['error']['code'], 'INVALID_PARAMS')

    def test_repl_recovery(self):
        """Recover the REPL after a failed request."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=':infer evaluate entropy(Sunny) --engine fuzzy --json\n:infer evaluate degree(Warm, 24) --json\n:quit\n',
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(err)['error']['code'], 'ENGINE_MISMATCH')
        self.assertEqual(json.loads(out)['value'], '3/5')


# !SECTION
