"""
:mod:`tests.test_analogy` module.

Test structural mappings between theories.

Notes
-----
Check tied suggestions, pinned mappings and the generated transfer overlay.
"""

import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory

from modellang_core.analogy import (
    command,
    read_plan,
    suggest_analogies,
    transfer_analogy,
    verify_analogy,
)
from modellang_core.database import Database
from tests.support.headers import compatibility_header

# SECTION: CONSTANTS


D = Path(__file__).resolve().parents[1] / 'examples/analogy'
A, B, P = D / 'ecology.model', D / 'education.model', D / 'transfer.model'
M = dict(
    Habitat='School',
    Meadow='Academy',
    Oak='Ada',
    Organism='Person',
    Plant='Student',
    Tree='Graduate',
    grows_in='studies_at',
)


# !SECTION


# SECTION: TESTS


class AnalogyTests(unittest.TestCase):
    """Exercise structural mappings between theories."""

    def setUp(self):
        """Prepare an isolated directory for the two theories."""
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, text):
        """
        Write a theory to the temporary project.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        text : str
            Source text to interpret.

        Returns
        -------
        Path
            Written file path.
        """
        path = self.root / (name + '.model')
        path.write_text(text)
        return path

    def pair(self, src='', dst=''):
        """
        Create source and target files with the same language header.

        Parameters
        ----------
        src : str, optional
            Source text to interpret.
        dst : str, optional
            Declarations for the target theory.

        Returns
        -------
        tuple
            Source and target paths in that order.
        """
        header = 'ontology: Shared\nversion: 1\nclasses:\n  A\n  B\n'
        return self.write('left', header + src), self.write('right', header + dst)

    def test_best(self):
        """Rank structural matches."""
        result = suggest_analogies(A, B)
        self.assertEqual(result['best_ties'], 1)
        best = result['candidates'][0]
        self.assertEqual(best['map'], M)
        self.assertEqual((best['matched'], best['features']), (6, 6))

    def test_pin(self):
        """Respect pinned symbol pairs."""
        for item in suggest_analogies(A, B, pins={'Plant': 'Person'})['candidates']:
            self.assertEqual(item['map']['Plant'], 'Person')

    def test_bad_mapping(self):
        """Reject incompatible mappings."""
        for changes in (
            {'Tree': 'School'},
            {'Tree': 'Ada'},
            {'Tree': 'Missing'},
            {'X': 'School'},
        ):
            with self.assertRaises(ValueError):
                verify_analogy(A, B, M | changes)
        with self.assertRaises(ValueError):
            verify_analogy(A, B, {})

    def test_same_file(self):
        """Check mappings within one file."""
        with self.assertRaises(ValueError):
            suggest_analogies(A, A)

    def test_ties(self):
        """Resolve equal scores deterministically."""
        a, b = self.pair()
        self.assertEqual(suggest_analogies(a, b, limit=1)['best_ties'], 2)
        out = self.root / 'plan.model'
        args = ['suggest', str(a), str(b), '-o', str(out)]
        with redirect_stderr(io.StringIO()):
            self.assertEqual(command(args), 2)
            self.assertFalse(out.exists())
            self.assertEqual(command(args + ['--rank', '2']), 0)
            self.assertEqual(command(args + ['--rank', '1']), 2)
        self.assertEqual(read_plan(out)[0]['status'], 'VERIFIED')
        with self.assertRaises(ValueError):
            transfer_analogy(out)

    def test_verify(self):
        """Verify a proposed mapping."""
        r, _ = read_plan(P)
        self.assertEqual(r['status'], 'VERIFIED')
        self.assertEqual([t['status'] for t in r['transfers']], ['TRANSFERRED'] * 2)

    def test_subset(self):
        """Check a selected subset of claims."""
        r = verify_analogy(A, B, M, theorems=['rooted'])
        self.assertEqual([t['name'] for t in r['transfers']], ['rooted'])

    def test_bad_selection(self):
        """Reject an invalid claim selection."""
        for names in [['missing'], ['rooted', 'rooted']]:
            with self.assertRaises(ValueError):
                verify_analogy(A, B, M, theorems=names)

    def test_overlay(self):
        """Compare the transfer overlay with the example."""
        self.assertEqual(transfer_analogy(P), (D / 'translated.model').read_text())

    def test_missing(self):
        """Handle missing mapping entries."""
        r, _ = read_plan(D / 'partial.model')
        self.assertEqual(r['mapping_status'], 'UNVERIFIED')
        self.assertEqual(
            [t['target_check']['status'] for t in r['transfers']],
            ['UNKNOWN'] * 2,
        )
        with self.assertRaises(ValueError):
            transfer_analogy(D / 'partial.model')

    def test_signature(self):
        """Check signature compatibility."""
        b = self.write(
            'broader',
            B.read_text().replace('domain: Student', 'domain: Person'),
        )
        r = verify_analogy(A, b, M, theorems=['living_tree'])
        self.assertEqual(r['transfers'][0]['target_check']['status'], 'PROVED')
        self.assertEqual(r['status'], 'BLOCKED')

    def test_indirect(self):
        """Check indirect consequences of a mapping."""
        b = self.write(
            'chain',
            B.read_text().replace(
                '    Student:\n      Graduate',
                '    Trainee:\n      Student:\n        Graduate',
            ),
        )
        self.assertEqual(verify_analogy(A, b, M)['status'], 'VERIFIED')

    def test_direction(self):
        """Preserve transfer direction."""
        self.assertEqual(
            verify_analogy(A, B, M | dict(Oak='Academy', Meadow='Ada'))['status'],
            'BLOCKED',
        )

    def test_no_leakage(self):
        """Keep source premises out of the target proof."""
        goal = 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n'
        ax = 'axioms:\n  inclusion: ∀ ?x. A(?x) ⇒ B(?x)\n'
        a, b = self.pair(ax + goal, goal)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        self.assertEqual(r['transfers'][0]['target_check']['status'], 'UNKNOWN')
        self.assertEqual(r['mapping_status'], 'UNVERIFIED')
        a, b = self.pair(goal, ax)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        self.assertEqual(r['mapping_status'], 'VERIFIED')
        self.assertEqual(r['status'], 'BLOCKED')

    def test_vacuity(self):
        """Identify vacuous implications."""
        ax = 'axioms:\n  empty: ∀ ?x. ¬A(?x)\n'
        a, b = self.pair(ax + 'theorems:\n  claim: ∀ ?x. A(?x) ⇒ B(?x)\n', ax)
        r = verify_analogy(a, b, dict(A='A', B='B'))
        self.assertEqual(r['transfers'][0]['target_check']['antecedent'], 'impossible')
        self.assertEqual(r['status'], 'BLOCKED')

    def test_contradiction(self):
        """Detect contradictory assumptions."""
        b = self.write('bad', B.read_text() + 'axioms:\n  deny: ¬Student(Ada)\n')
        with self.assertRaises(ValueError):
            verify_analogy(A, b, M)

    def test_escape(self):
        """Check path and identifier boundaries."""
        (self.root / A.name).symlink_to(A)
        with self.assertRaises(ValueError):
            read_plan(self.write('plan', P.read_text()))

    def test_gate(self):
        """Enforce analogy prerequisites."""
        with self.assertRaises(ValueError):
            read_plan(
                self.write(
                    'plan',
                    P.read_text().replace('version: 1', compatibility_header(26)),
                ),
            )

    def test_history(self):
        """Check mappings across stored revisions."""
        with Database(':memory:') as db:
            for p in [D / 'partial.model', P]:
                db.load(p.read_text(), p)
            self.assertEqual(db.analogy('EcologyEducation', at=1)['status'], 'BLOCKED')
            self.assertEqual(db.analogy('EcologyEducation')['status'], 'VERIFIED')

    def test_attribute(self):
        """Map attributes between theories."""
        sig = 'attributes:\n  size:\n    domain: A\n    range: PositiveInteger\n'
        a, b = self.pair(sig, sig.replace('PositiveInteger', 'Boolean'))
        with self.assertRaisesRegex(ValueError, 'incompatible attribute types'):
            verify_analogy(a, b, dict(A='A', B='B', size='size'))

    def test_rule(self):
        """Translate a rule through the mapping."""
        rule = 'rules:\n  inclusion: ?x is_a A ⇒ ?x is_a B\n'
        a, b = self.pair(rule, rule.replace('?x', '?y'))
        self.assertEqual(verify_analogy(a, b, dict(A='A', B='B'))['status'], 'VERIFIED')
        a, b = self.pair(rule)
        self.assertEqual(verify_analogy(a, b, dict(A='A', B='B'))['status'], 'BLOCKED')

    def test_definition(self):
        """Check mapped definitions."""
        definition = 'definitions:\n  Both(?x): A(?x) ∧ B(?x)\n'
        a, b = self.pair(definition, definition.replace('∧', '∨'))
        self.assertEqual(
            verify_analogy(a, b, dict(A='A', B='B', Both='Both'))['status'],
            'BLOCKED',
        )


# !SECTION
