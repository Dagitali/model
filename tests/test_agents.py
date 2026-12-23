"""
:mod:`tests.test_agents` module.

Test knowledge and belief in finite models.

Notes
-----
Exercise nested queries, missing relations and invalid frames.
"""

import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from modellang_core import Database, decode_modal, encode_modal, parse
from modellang_core.modal import collect_agents, parse_formula, query
from modellang_core.syntax import tree
from tests.support.headers import compatibility_header
from tests.test_release import invoke

# SECTION: CONSTANTS


ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'examples/modal/agents.model'
SRC = FILE.read_text(encoding='utf8')
BASE = SRC.split('prove:')[0]


# !SECTION


# SECTION: FIXTURES


def frame(src=BASE):
    """
    Extract the named modal frame from a linked ontology.

    Parameters
    ----------
    src : str, optional
        Source text to interpret.

    Returns
    -------
    dict
        World and agent declarations for the example.
    """
    name, facts, _, _ = parse(src)
    return facts.schema['modal'][name]


# !SECTION


# SECTION: TESTS


class AgentTests(TestCase):
    """Exercise knowledge and belief in finite models."""

    def test_actual(self):
        """Check the actual world's knowledge claims."""
        f = frame()
        for text, status in [
            ('Raining', 'PROVED'),
            ('Alice knows Raining', 'PROVED'),
            ('Bob knows Raining', 'REFUTED'),
            ('Bob knows not Raining', 'REFUTED'),
            ('Bob believes not Raining', 'PROVED'),
            ('Bob believes Raining', 'REFUTED'),
            ('Bob knows Cloudy', 'PROVED'),
        ]:
            self.assertEqual(query(f, 'Actual', text)['status'], status, text)

    def test_nested(self):
        """Evaluate nested beliefs."""
        f = frame()
        result = query(f, 'Actual', 'Bob believes (Alice knows not Raining)')
        self.assertEqual(result['status'], 'PROVED')
        self.assertEqual(
            result['alternatives'],
            [
                dict(world='Actual', agent='Bob', operator='believes', worlds=['Dry']),
                dict(world='Dry', agent='Alice', operator='knows', worlds=['Dry']),
            ],
        )
        self.assertEqual(
            query(f, 'Actual', 'Bob believes (actually Raining)')['status'],
            'PROVED',
        )

    def test_open(self):
        """Preserve uncertainty in an open frame."""
        f = frame(BASE.replace('complete', 'open'))
        self.assertEqual(query(f, 'Actual', 'Bob knows Raining')['status'], 'UNKNOWN')
        self.assertEqual(
            query(f, 'Actual', 'Bob believes not Raining')['status'],
            'UNKNOWN',
        )
        self.assertEqual(query(f, 'Actual', 'Alice knows Raining')['status'], 'PROVED')

    def test_laws(self):
        """Check modal laws for agents."""
        rows = parse(SRC + '  - Bob believes P implies P\n')[1].modal_results
        self.assertEqual([r['status'] for r in rows], ['PROVED'] * 17 + ['REFUTED'])
        witness = rows[-1]['countermodel']
        self.assertTrue(witness['assignment']['Dry']['P'])
        self.assertFalse(witness['assignment']['Actual']['P'])
        self.assertEqual(witness['agents']['Bob']['belief']['Actual'], ['Dry'])

    def test_kd45_exhaustive(self):
        """Exhaustively check KD45 belief relations."""
        names = 'ABC'
        for mask in range(512):
            edges = {
                w: [v for j, v in enumerate(names) if mask & (1 << (3 * i + j))]
                for i, w in enumerate(names)
            }
            serial = all(edges.values())
            transitive = all(
                c in edges[a]
                for a, b, c in product(names, repeat=3)
                if b in edges[a] and c in edges[b]
            )
            euclidean = all(
                c in edges[b]
                for a, b, c in product(names, repeat=3)
                if b in edges[a] and c in edges[a]
            )
            src = 'Ann:\n  belief:\n' + ''.join(
                f'    {a}: [{', '.join(v)}]\n' for a, v in edges.items()
            )
            try:
                collect_agents(tree(src), edges)
            except ValueError:
                valid = False
            else:
                valid = True
            self.assertEqual(valid, serial and transitive and euclidean, edges)

    def test_bad_frames(self):
        """Reject invalid agent frames."""
        for a, b in [
            ('version: 1', compatibility_header(26)),
            ('Alice:', 'not:'),
            ('belief: [Dry]', 'belief: []'),
            ('belief: [Dry]', 'belief: [Elsewhere]'),
            ('- [Actual, Dry]', '- [Actual]'),
            ('- [Actual, Dry]', '- []'),
            ('- [Actual, Dry]', '- [Nowhere]'),
            ('- [Actual, Dry]', '- [Dry, Dry]'),
            ('- [Actual, Dry]', '- [Actual, Dry]\n      - [Actual]'),
            ('Dry: [Dry]', 'Dry: [Actual, Dry]'),
            ('      Dry: [Dry]\n', ''),
            ('knowledge:', 'memory:'),
        ]:
            with self.subTest(b=b), self.assertRaises(ValueError):
                frame(BASE.replace(a, b))

    def test_missing_relation(self):
        """Handle an absent accessibility relation."""
        f = frame(BASE.replace('    belief: [Dry]\n', ''))
        for expr in [
            'Bob believes P',
            'Unknown knows P',
            'necessarily Unknown knows P',
            'Alice knows (Bob believes P)',
            'Bob knows',
        ]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                query(f, 'Actual', expr)

    def test_negation_scope(self):
        """Keep negation within its intended scope."""
        self.assertNotEqual(
            parse_formula('not Bob knows P'),
            parse_formula('Bob knows not P'),
        )
        self.assertEqual(
            parse_formula('Bob knows P and Q'),
            parse_formula('(Bob knows P) and Q'),
        )
        self.assertEqual(
            parse_formula('Alice knows Bob believes P'),
            parse_formula('Alice knows (Bob believes P)'),
        )

    def test_premise(self):
        """Distinguish modal premises from goals."""
        src = BASE.replace('complete', 'open').replace(
            'facts: [Raining, Cloudy]',
            'facts:\n      - Bob knows Raining',
        )
        self.assertEqual(query(frame(src), 'Dry', 'Raining')['status'], 'PROVED')
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            frame(src.replace('facts: [Cloudy]', 'facts:\n      - not Raining'))

    def test_generic_edges(self):
        """Check generic accessibility edges."""
        f = frame(BASE + 'accessibility:\n  Actual: [Dry]\n')
        self.assertEqual(query(f, 'Actual', 'necessarily Raining')['status'], 'REFUTED')
        self.assertEqual(query(f, 'Actual', 'Alice knows Raining')['status'], 'PROVED')
        self.assertEqual(
            query(f, 'Actual', 'possibly Bob believes not Raining')['alternatives'][0][
                'world'
            ],
            'Dry',
        )

    def test_english(self):
        """Translate statements about agents."""
        for s in [
            'Alice knows that Bob believes that it is not raining.',
            'Bob believes that Ada is a teacher.',
            'Alice knows that it rains.',
        ]:
            formula = encode_modal(s)
            self.assertEqual(
                parse_formula(encode_modal(decode_modal(formula))),
                parse_formula(formula),
            )
        self.assertEqual(
            decode_modal('Alice knows Bob believes ¬Raining'),
            'Alice knows that Bob believes that it is not raining.',
        )
        self.assertEqual(
            encode_modal('Alice knows that it rains.'),
            'Alice knows Raining',
        )

    def test_persistence(self):
        """Preserve agent relations in stored snapshots."""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'reports.modeldb'
            with Database(path, create=True) as db:
                db.load(BASE)
                db.load(BASE.replace('belief: [Dry]', 'belief: [Actual]'))
                for rev, expected in [(1, 'REFUTED'), (2, 'PROVED')]:
                    self.assertEqual(
                        db.modal('RainReport', 'Actual', 'Bob believes Raining', rev)[
                            'status'
                        ],
                        expected,
                    )

    def test_cli(self):
        """Run agent queries through the CLI."""
        code, out, err = invoke('modal', 'agents', str(FILE))
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(json.loads(out)['Bob']['knowledge']['Dry'], ['Actual', 'Dry'])
        code, out, err = invoke(
            'modal',
            'ask',
            str(FILE),
            'Actual',
            'Alice knows (Bob believes not Raining)',
        )
        self.assertEqual(json.loads(out)['status'], 'PROVED')
        self.assertEqual(invoke('modal', 'agents', '--help')[0], 0)
        self.assertEqual(
            invoke('modal', 'ask', str(FILE), 'Actual', 'Eve knows P')[0],
            2,
        )

    def test_repl(self):
        """Query beliefs in an interactive session."""
        code, out, err = invoke(
            'repl',
            str(FILE),
            source=(ROOT / 'examples/repl/agents.repl').read_text(),
        )
        self.assertEqual((code, err), (0, ''))
        self.assertIn('"status": "REFUTED"', out)
        self.assertIn('"operator": "believes"', out)
        self.assertIn('"status": "PROVED"', out)


# !SECTION
